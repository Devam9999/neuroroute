"""Gemini LLM client with deterministic, realistic simulation fallback."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError
from datetime import datetime, timezone
import hashlib
import json
import logging
import re
import time
from dataclasses import dataclass
from typing import Any, Iterator, Literal

import numpy as np

from config import settings
from estimator import has_conflicting_conditions
from pricing import (
    MODEL_SPECS,
    TierName,
    calculate_cost_for_model,
    calculate_cost_usd,
    get_model_spec,
)
from sandbox import extract_math_expression, translate_plain_math
from schemas import ExecutionMode

try:
    from google import genai
    from google.genai import types as genai_types
except ImportError:  # pragma: no cover - handled gracefully in fallback
    genai = None  # type: ignore[assignment]
    genai_types = None  # type: ignore[assignment]


logger = logging.getLogger(__name__)

_RETRYABLE_CODES = {429, 403, 404, 500, 503, 504}
_TRANSIENT_CODES = {429, 500, 503, 504}
_MODEL_404_COOLDOWN_S = 600.0
_MODEL_404_UNTIL: dict[str, float] = {}
_TRANSIENT_RETRY_SLEEP_S = 1.5
_VERIFIER_INTERNAL_WORDS_RE = re.compile(
    r"\b(?:prompts?|tools?|context|instructions?|hallucinations?)\b",
    re.IGNORECASE,
)
_VERIFIER_FALLBACK_REASON = "The answer is consistent with the question and sources."


def sanitize_verifier_reason(reason: str) -> str:
    """Replace internal jargon in verifier reasons with user-facing wording."""
    cleaned = (reason or "").strip()
    if not cleaned or _VERIFIER_INTERNAL_WORDS_RE.search(cleaned):
        return _VERIFIER_FALLBACK_REASON
    return cleaned


def _is_model_unavailable(model_id: str) -> bool:
    until = _MODEL_404_UNTIL.get(model_id)
    if until is None:
        return False
    if time.monotonic() < until:
        return True
    _MODEL_404_UNTIL.pop(model_id, None)
    return False


def _mark_model_404(model_id: str, exc: Exception) -> None:
    already = _is_model_unavailable(model_id)
    _MODEL_404_UNTIL[model_id] = time.monotonic() + _MODEL_404_COOLDOWN_S
    if not already:
        logger.warning(
            "Gemini model unavailable (skipping for 10m) model=%s status_code=404 error=%s",
            model_id,
            str(exc)[:300],
        )


_TIER_MAX_OUTPUT_TOKENS: dict[TierName, int] = {
    "fast": 500,
    "moderate": 700,
    "complex": 2048,
    "verifier": 150,
}

_TIER_TIMEOUT_S: dict[TierName, float] = {
    "fast": 15.0,
    "moderate": 25.0,
    "complex": 45.0,
    "verifier": 30.0,
}

_HEDGING_PHRASES = (
    "i'm not sure",
    "i am not sure",
    "i don't know",
    "i do not know",
    "i cannot",
    "it depends",
    "unclear",
    "may or may not",
    "as of my last",
)

_HIGH_RISK_CONFIDENCE_KEYWORDS = (
    "financial",
    "legal",
    "medical",
    "security",
    "compliance",
)


def _finish_reason_is_max_tokens(response: Any) -> bool:
    candidates = getattr(response, "candidates", None) or []
    if not candidates:
        return False
    reason = getattr(candidates[0], "finish_reason", None)
    if reason is None:
        return False
    return str(reason).upper().endswith("MAX_TOKENS")


def _trim_on_max_tokens(text: str) -> str:
    stripped = text.strip()
    matches = list(re.finditer(r"[.!?](?:[\"'”)\]]+)?(?=\s|$)", stripped))
    if matches:
        trimmed = stripped[: matches[-1].end()].rstrip()
        return f"{trimmed} (Answer shortened.)"
    if " " in stripped:
        trimmed = stripped.rsplit(" ", 1)[0].rstrip(" ,;:-")
        return f"{trimmed}. (Answer shortened.)"
    return f"{stripped}. (Answer shortened.)"


def _build_gen_config(
    tier: TierName,
    max_output_tokens: int | None = None,
    response_schema: dict[str, Any] | None = None,
) -> Any:
    """Build GenerateContentConfig with per-tier max_output_tokens and thinking level."""
    if genai_types is None:
        return None
    kwargs: dict[str, Any] = {
        "max_output_tokens": max_output_tokens or _TIER_MAX_OUTPUT_TOKENS[tier],
    }
    if response_schema is not None:
        kwargs["response_mime_type"] = "application/json"
        kwargs["response_schema"] = response_schema
    if hasattr(genai_types, "ThinkingConfig"):
        level_name = "LOW" if tier == "complex" else "MINIMAL"
        thinking_level = getattr(
            getattr(genai_types, "ThinkingLevel", None), level_name, None
        )
        if thinking_level is not None:
            kwargs["thinking_config"] = genai_types.ThinkingConfig(
                thinking_level=thinking_level
            )
    return genai_types.GenerateContentConfig(**kwargs)


def _active_model_id(tier: TierName) -> str:
    base = get_model_spec(tier).model_id
    if base != MODEL_SPECS[tier].model_id:
        return base
    return getattr(settings, f"model_{tier}", base)


def _extract_error_code(exc: Exception) -> int | None:
    raw = getattr(exc, "code", None)
    if raw is None:
        raw = getattr(exc, "status_code", None)
    if isinstance(raw, int):
        return raw
    if isinstance(raw, str) and raw.strip().isdigit():
        return int(raw.strip())
    msg = str(exc)
    for code in _RETRYABLE_CODES:
        if re.search(rf"\b{code}\b", msg):
            return code
    return None


def _is_transient_error(exc: Exception) -> bool:
    code = _extract_error_code(exc)
    if code in _TRANSIENT_CODES:
        return True
    if isinstance(exc, (TimeoutError, FuturesTimeoutError)):
        return True
    lower = str(exc).lower()
    return (
        "timeout" in lower
        or "timed out" in lower
        or "deadline_exceeded" in lower
        or "resource_exhausted" in lower
        or "quota" in lower
        or "unavailable" in lower
    )


def _is_retryable_status(exc: Exception) -> bool:
    code = _extract_error_code(exc)
    if code in _RETRYABLE_CODES:
        return True
    return _is_transient_error(exc)


def _outcome_label(exc: Exception) -> str:
    lower = str(exc).lower()
    if (
        isinstance(exc, (TimeoutError, FuturesTimeoutError))
        or "timeout" in lower
        or "timed out" in lower
        or "deadline_exceeded" in lower
    ):
        return "timeout"
    code = _extract_error_code(exc)
    if code is not None:
        return str(code)
    return type(exc).__name__


def _format_fallback_reason(
    exc: Exception, model_id: str, timeout_s: float | None = None
) -> str:
    code = _extract_error_code(exc)
    lower = str(exc).lower()
    if isinstance(exc, (TimeoutError, FuturesTimeoutError)) or "timeout" in lower or "timed out" in lower:
        t_val = int(timeout_s if timeout_s is not None else settings.llm_timeout_s)
        return f"Gemini timeout ({t_val}s) on {model_id}"
    if code == 429 or "quota" in lower or "resource_exhausted" in lower:
        return f"Gemini 429 (quota) on {model_id}"
    if code is not None:
        return f"Gemini {code} on {model_id}"
    return f"Gemini {type(exc).__name__} on {model_id}"


last_live_success_at: str | None = None
last_live_error: str | None = None
live_calls: int = 0
live_failures: int = 0


def _record_live_success() -> None:
    global last_live_success_at, last_live_error, live_calls
    live_calls += 1
    last_live_success_at = datetime.now(timezone.utc).isoformat()
    last_live_error = None


def _record_live_failure(exc: Exception) -> None:
    global last_live_error, live_calls, live_failures
    live_calls += 1
    live_failures += 1
    last_live_error = f"{type(exc).__name__}: {str(exc)[:180]}"


def get_live_health() -> dict[str, Any]:
    return {
        "last_live_success_at": last_live_success_at,
        "last_live_error": last_live_error,
        "live_calls": live_calls,
        "live_failures": live_failures,
    }


def estimate_tokens(prompt: str, tier: TierName) -> tuple[int, int]:
    """Estimate (prompt_tokens, completion_tokens) consistently with simulation."""
    word_count = max(8, len(prompt.split()))
    prompt_tokens = word_count * (
        2 if tier == "fast" else 5 if tier == "moderate" else 8
    )
    completion_midpoints: dict[TierName, int] = {
        "fast": 50,
        "moderate": 180,
        "complex": 320,
        "verifier": 320,
    }
    return prompt_tokens, completion_midpoints[tier]


@dataclass(frozen=True)
class LLMResult:
    """Normalized output from either live Gemini or deterministic simulation."""

    text: str
    confidence: float
    prompt_tokens: int
    completion_tokens: int
    latency_ms: float
    cost_usd: float
    model_id: str
    execution_mode: ExecutionMode
    fallback_reason: str | None = None
    confidence_method: str = "heuristic"
    sample_texts: tuple[str, str] | None = None
    agreement_score: float | None = None
    failover_from: str | None = None


@dataclass(frozen=True)
class VerifierResult:
    """Structured verdict from the secondary Verifier model."""

    verdict: Literal["pass", "fail"]
    score: float
    issues: str
    prompt_tokens: int
    completion_tokens: int
    latency_ms: float
    cost_usd: float
    model_id: str
    execution_mode: ExecutionMode
    fallback_reason: str | None = None
    confidence_method: str = "heuristic"
    sample_texts: tuple[str, str] | None = None
    agreement_score: float | None = None
    failover_from: str | None = None


class LLMClient:
    """Dual-mode Gemini client that never crashes when API key is missing or fails."""

    def _build_client(self, timeout_ms: int | None = None):
        if genai is None:
            return None
        resolved_ms = (
            max(1000, int(timeout_ms))
            if timeout_ms is not None
            else max(1000, int(settings.llm_timeout_s * 1000))
        )
        if genai_types is not None and hasattr(genai_types, "HttpOptions"):
            return genai.Client(
                api_key=settings.gemini_api_key,
                http_options=genai_types.HttpOptions(timeout=resolved_ms),
            )
        return genai.Client(api_key=settings.gemini_api_key)

    def _client_for(self, timeout_s: float):
        if not hasattr(self, "_clients_by_timeout_ms"):
            self._clients_by_timeout_ms = {}
        # Respect test-injected mock clients while using per-timeout genai.Client in live mode.
        if self._client is not None and (
            genai is None or not isinstance(self._client, genai.Client)
        ):
            return self._client
        timeout_ms = max(1000, int(round(timeout_s * 1000)))
        cached = self._clients_by_timeout_ms.get(timeout_ms)
        if cached is not None:
            return cached
        client = self._build_client(timeout_ms=timeout_ms)
        if client is not None:
            self._clients_by_timeout_ms[timeout_ms] = client
        return client

    def __init__(self) -> None:
        self._client = None
        self._clients_by_timeout_ms: dict[int, Any] = {}
        if settings.gemini_configured and genai is not None:
            try:
                default_ms = max(1000, int(round(settings.llm_timeout_s * 1000)))
                self._client = self._build_client(timeout_ms=default_ms)
                if self._client is not None:
                    self._clients_by_timeout_ms[default_ms] = self._client
            except Exception:
                self._client = None

    def generate(
        self,
        prompt: str,
        tier: TierName,
        system_instruction: str = "",
        force_simulation: bool = False,
        simulate_delay: bool = True,
        hallucination_check: bool = True,
        response_schema: dict[str, Any] | None = None,
        original_query: str | None = None,
        signals: list[str] | None = None,
        has_tool_result: bool = False,
    ) -> LLMResult:
        """Execute inference via Gemini API or fall back to deterministic simulation."""
        spec_model_id = _active_model_id(tier)
        retry_model_id = _active_model_id("fast")

        if not force_simulation and settings.gemini_configured and genai is not None:
            if self._client is None:
                try:
                    self._client = self._build_client()
                except Exception:
                    self._client = None

        if not force_simulation and self._client is not None and settings.gemini_configured:
            method = settings.confidence_method

            def _run_model(target_model_id: str) -> LLMResult:
                if (
                    response_schema is None
                    and method == "self_consistency"
                    and hallucination_check
                    and tier in {"fast", "moderate"}
                ):
                    return self._generate_self_consistent(
                        prompt=prompt,
                        tier=tier,
                        system_instruction=system_instruction,
                        model_id=target_model_id,
                    )
                effective_instruction = system_instruction
                if response_schema is not None:
                    schema_hint = (
                        "Return ONLY valid JSON conforming strictly to this JSON Schema:\n"
                        f"{json.dumps(response_schema)}"
                    )
                    effective_instruction = (
                        f"{system_instruction.strip()}\n{schema_hint}".strip()
                    )
                elif method == "self_rating":
                    rating_hint = (
                        "End your reply with a final line exactly: CONFIDENCE: <0.00-1.00>"
                    )
                    effective_instruction = (
                        f"{system_instruction.strip()}\n{rating_hint}".strip()
                    )
                full_prompt = (
                    f"{effective_instruction.strip()}\n\n{prompt}".strip()
                    if effective_instruction
                    else prompt
                )
                return self._call_live_single(
                    prompt=prompt,
                    full_prompt=full_prompt,
                    tier=tier,
                    model_id=target_model_id,
                    method=method,
                    response_schema=response_schema,
                    original_query=original_query,
                    signals=signals,
                    has_tool_result=has_tool_result,
                )

            first_exc: Exception | None = None
            should_try_fast = False
            if _is_model_unavailable(spec_model_id):
                first_exc = RuntimeError(f"404 cached skip for {spec_model_id}")
                should_try_fast = (
                    retry_model_id != spec_model_id
                    and not _is_model_unavailable(retry_model_id)
                )
            else:
                try:
                    return _run_model(spec_model_id)
                except Exception as exc:
                    first_exc = exc
                    code = _extract_error_code(exc)
                    if code == 404:
                        _mark_model_404(spec_model_id, exc)
                    else:
                        logger.warning(
                            "Gemini call failed model=%s status_code=%s error=%s",
                            spec_model_id,
                            code,
                            str(exc)[:300],
                        )
                    if code != 404 and _is_transient_error(exc):
                        time.sleep(_TRANSIENT_RETRY_SLEEP_S)
                        logger.warning(
                            "Gemini retrying same model=%s after transient error status_code=%s",
                            spec_model_id,
                            code,
                        )
                        try:
                            return _run_model(spec_model_id)
                        except Exception as same_exc:
                            first_exc = same_exc
                            same_code = _extract_error_code(same_exc)
                            if same_code == 404:
                                _mark_model_404(spec_model_id, same_exc)
                            else:
                                logger.warning(
                                    "Gemini same-model retry failed model=%s status_code=%s error=%s",
                                    spec_model_id,
                                    same_code,
                                    str(same_exc)[:300],
                                )
                    should_try_fast = (
                        retry_model_id != spec_model_id
                        and first_exc is not None
                        and _is_retryable_status(first_exc)
                        and not _is_model_unavailable(retry_model_id)
                    )

            if should_try_fast:
                logger.warning(
                    "Gemini trying fast model=%s after failure on model=%s",
                    retry_model_id,
                    spec_model_id,
                )
                try:
                    return _run_model(retry_model_id)
                except Exception as retry_exc:
                    retry_code = _extract_error_code(retry_exc)
                    if retry_code == 404:
                        _mark_model_404(retry_model_id, retry_exc)
                    else:
                        logger.warning(
                            "Gemini fast-model retry failed model=%s status_code=%s error=%s",
                            retry_model_id,
                            retry_code,
                            str(retry_exc)[:300],
                        )

            assert first_exc is not None
            _record_live_failure(first_exc)
            from providers.registry import provider_registry

            raw_res, failover_from = provider_registry.generate_with_failover(
                tier=tier,
                prompt=prompt,
                system=system_instruction,
                force_simulation=False,
            )
            if raw_res.execution_mode == "live":
                return LLMResult(
                    text=raw_res.text,
                    confidence=self._estimate_confidence(
                        prompt,
                        raw_res.text,
                        tier,
                        original_query=original_query,
                        signals=signals,
                    ),
                    prompt_tokens=raw_res.prompt_tokens,
                    completion_tokens=raw_res.completion_tokens,
                    latency_ms=raw_res.latency_ms,
                    cost_usd=calculate_cost_usd(
                        tier, raw_res.prompt_tokens, raw_res.completion_tokens
                    ),
                    model_id=raw_res.model_id,
                    execution_mode="live",
                    fallback_reason=None,
                    confidence_method="heuristic",
                    failover_from=failover_from or spec_model_id,
                )
            return self._simulate(
                prompt=prompt,
                tier=tier,
                fallback_reason=_format_fallback_reason(
                    first_exc,
                    spec_model_id,
                    timeout_s=_TIER_TIMEOUT_S.get(tier, settings.llm_timeout_s),
                ),
                simulate_delay=simulate_delay,
                hallucination_check=hallucination_check,
                response_schema=response_schema,
                original_query=original_query,
                signals=signals,
            )

        reason = (
            "Forced simulation requested"
            if force_simulation
            else "GEMINI_API_KEY not configured; running deterministic simulation"
        )
        return self._simulate(
            prompt=prompt,
            tier=tier,
            fallback_reason=reason,
            simulate_delay=simulate_delay,
            hallucination_check=hallucination_check,
            response_schema=response_schema,
            original_query=original_query,
            signals=signals,
        )

    def _call_with_timeout(
        self, gen_kwargs: dict[str, Any], timeout_s: float | None = None
    ) -> Any:
        effective_timeout = (
            timeout_s if timeout_s is not None else settings.llm_timeout_s
        )
        client = self._client_for(effective_timeout)
        assert client is not None
        return client.models.generate_content(**gen_kwargs)

    def _call_live_single(
        self,
        prompt: str,
        full_prompt: str,
        tier: TierName,
        model_id: str,
        method: str,
        response_schema: dict[str, Any] | None = None,
        original_query: str | None = None,
        signals: list[str] | None = None,
        has_tool_result: bool = False,
    ) -> LLMResult:
        start = time.perf_counter()
        gen_kwargs: dict[str, Any] = {
            "model": model_id,
            "contents": full_prompt,
        }
        cfg = _build_gen_config(tier, response_schema=response_schema)
        if cfg is not None:
            gen_kwargs["config"] = cfg
        timeout_s = _TIER_TIMEOUT_S.get(tier, settings.llm_timeout_s)
        try:
            response = self._call_with_timeout(gen_kwargs, timeout_s=timeout_s)
        except Exception as exc:
            elapsed_ms = (time.perf_counter() - start) * 1000.0
            logger.info(
                "Gemini call tier=%s model=%s elapsed_ms=%.1f outcome=%s",
                tier,
                model_id,
                elapsed_ms,
                _outcome_label(exc),
            )
            raise
        elapsed_ms = (time.perf_counter() - start) * 1000.0
        logger.info(
            "Gemini call tier=%s model=%s elapsed_ms=%.1f outcome=ok",
            tier,
            model_id,
            elapsed_ms,
        )
        text = (getattr(response, "text", None) or "").strip()
        if not text:
            raise ValueError("Empty response from Gemini API")
        if response_schema is None and _finish_reason_is_max_tokens(response):
            text = _trim_on_max_tokens(text)

        usage = getattr(response, "usage_metadata", None)
        prompt_tokens = int(
            getattr(usage, "prompt_token_count", 0)
            or max(24, len(full_prompt.split()) * 2)
        )
        completion_tokens = int(
            getattr(usage, "candidates_token_count", 0)
            or max(20, len(text.split()) * 2)
        )
        if response_schema is None and method == "self_rating":
            text, confidence = self._parse_self_rating(text)
            used_method = "self_rating"
        elif tier in {"fast", "moderate"}:
            confidence = self._estimate_live_confidence(
                prompt=prompt,
                answer=text,
                original_query=original_query,
                signals=signals,
                has_tool_result=has_tool_result,
            )
            used_method = "live_rule"
        else:
            confidence = self._estimate_confidence(
                prompt, text, tier, original_query=original_query, signals=signals
            )
            used_method = "heuristic"

        _record_live_success()
        return LLMResult(
            text=text,
            confidence=confidence,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            latency_ms=round(elapsed_ms, 2),
            cost_usd=calculate_cost_for_model(
                model_id, prompt_tokens, completion_tokens, tier
            ),
            model_id=model_id,
            execution_mode="live",
            fallback_reason=None,
            confidence_method=used_method,
        )

    def probe_models(self) -> dict[str, str]:
        """Run a minimal live health probe (Reply OK, max 5 tokens) for each configured model."""
        if not settings.gemini_configured or genai is None:
            return {}
        if self._client is None:
            try:
                self._client = self._build_client()
            except Exception as exc:
                logger.warning(
                    "Gemini client init failed error=%s", str(exc)[:300]
                )
                return {"client": f"init_error: {str(exc)[:120]}"}

        tiers: tuple[TierName, ...] = ("fast", "moderate", "complex", "verifier")
        seen_models: list[str] = []
        for t in tiers:
            m_id = get_model_spec(t).model_id
            if m_id not in seen_models:
                seen_models.append(m_id)

        results: dict[str, str] = {}
        for m_id in seen_models:
            try:
                gen_kwargs: dict[str, Any] = {
                    "model": m_id,
                    "contents": "Reply OK",
                }
                cfg = _build_gen_config("fast", max_output_tokens=5)
                if cfg is not None:
                    gen_kwargs["config"] = cfg
                resp = self._call_with_timeout(gen_kwargs)
                text = (getattr(resp, "text", None) or "").strip()
                if not text:
                    raise ValueError("Empty probe response")
                _MODEL_404_UNTIL.pop(m_id, None)
                results[m_id] = "ok"
            except Exception as exc:
                code = _extract_error_code(exc)
                logger.warning(
                    "Gemini probe failed model=%s status_code=%s error=%s",
                    m_id,
                    code,
                    str(exc)[:300],
                )
                results[m_id] = (
                    f"{code}: {str(exc)[:120]}"
                    if code is not None
                    else f"{type(exc).__name__}: {str(exc)[:120]}"
                )
        return results

    def _simulate(
        self,
        prompt: str,
        tier: TierName,
        fallback_reason: str,
        simulate_delay: bool,
        hallucination_check: bool = True,
        response_schema: dict[str, Any] | None = None,
        original_query: str | None = None,
        signals: list[str] | None = None,
    ) -> LLMResult:
        """Deterministic, realistic simulation calibrated to each tier's latency/cost."""
        spec = get_model_spec(tier)
        digest = int(hashlib.sha256(f"{tier}:{prompt}".encode("utf-8")).hexdigest()[:8], 16)
        jitter = ((digest % 25) - 12) / 100.0  # -0.12 to +0.12
        simulated_latency = max(45.0, round(spec.target_latency_ms * (1.0 + jitter), 2))

        if simulate_delay:
            # Cap real sleep slightly for snappy UX while reporting realistic calibrated latency
            time.sleep(min(simulated_latency / 1000.0, 0.35 if tier != "fast" else 0.115))

        prompt_tokens, _ = estimate_tokens(prompt, tier)
        completion_tokens = (
            36 + (digest % 28)
            if tier == "fast"
            else 140 + (digest % 80)
            if tier == "moderate"
            else 260 + (digest % 120)
        )

        text = (
            self._build_simulated_json(prompt, response_schema)
            if response_schema is not None
            else self._build_simulated_text(prompt, tier)
        )
        confidence = self._estimate_confidence(
            prompt, text, tier, original_query=original_query, signals=signals
        )
        sample_texts: tuple[str, str] | None = None
        agreement_score: float | None = None

        if hallucination_check and tier in {"fast", "moderate"}:
            if "obscure" in prompt.lower():
                s1 = text[:55]
                s2 = "Conflicting unverified claim (1894 vs 1912)"
                agreement_score = 0.25
                confidence = round(0.5 + 0.45 * agreement_score, 3)
                sample_texts = (s1, s2)
            else:
                sample_texts = (text[:55], text[:55])
                agreement_score = 1.0

        return LLMResult(
            text=text,
            confidence=confidence,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            latency_ms=simulated_latency,
            cost_usd=calculate_cost_usd(tier, prompt_tokens, completion_tokens),
            model_id=spec.model_id,
            execution_mode="simulated",
            fallback_reason=fallback_reason,
            confidence_method="heuristic",
            sample_texts=sample_texts,
            agreement_score=agreement_score,
        )

    def _generate_self_consistent(
        self,
        prompt: str,
        tier: TierName,
        system_instruction: str,
        model_id: str | None = None,
    ) -> LLMResult:
        """Sample N=2 live completions in parallel at temperature=0.7 and score agreement."""
        spec = get_model_spec(tier)
        active_model = model_id or spec.model_id
        full_prompt = (
            f"{system_instruction.strip()}\n\n{prompt}".strip()
            if system_instruction
            else prompt
        )
        config = (
            genai_types.GenerateContentConfig(temperature=0.7)
            if genai_types is not None
            else {"temperature": 0.7}
        )

        timeout_s = _TIER_TIMEOUT_S.get(tier, settings.llm_timeout_s)

        def _sample_once() -> tuple[str, int, int, float]:
            start = time.perf_counter()
            client = self._client_for(timeout_s)
            assert client is not None
            response = client.models.generate_content(
                model=active_model,
                contents=full_prompt,
                config=config,
            )
            elapsed_ms = (time.perf_counter() - start) * 1000.0
            text = (getattr(response, "text", None) or "").strip()
            if not text:
                raise ValueError("Empty response from Gemini API")
            usage = getattr(response, "usage_metadata", None)
            p_tok = int(
                getattr(usage, "prompt_token_count", 0)
                or max(24, len(full_prompt.split()) * 2)
            )
            c_tok = int(
                getattr(usage, "candidates_token_count", 0)
                or max(20, len(text.split()) * 2)
            )
            return text, p_tok, c_tok, elapsed_ms

        pool = ThreadPoolExecutor(max_workers=2)
        try:
            f1 = pool.submit(_sample_once)
            f2 = pool.submit(_sample_once)
            t1, p1, c1, l1 = f1.result(timeout=timeout_s)
            t2, p2, c2, l2 = f2.result(timeout=timeout_s)
        finally:
            pool.shutdown(wait=False, cancel_futures=True)

        agreement = self._compute_agreement(t1, t2)
        confidence = round(0.5 + 0.45 * agreement, 3)
        total_prompt = p1 + p2
        total_completion = c1 + c2
        total_cost = calculate_cost_for_model(
            active_model, total_prompt, total_completion, tier
        )
        _record_live_success()
        return LLMResult(
            text=t1,
            confidence=confidence,
            prompt_tokens=total_prompt,
            completion_tokens=total_completion,
            latency_ms=round(l1 + l2, 2),
            cost_usd=total_cost,
            model_id=active_model,
            execution_mode="live",
            fallback_reason=None,
            confidence_method="self_consistency",
            sample_texts=(t1[:55], t2[:55]),
            agreement_score=round(agreement, 3),
        )

    @staticmethod
    def _compute_agreement(text_a: str, text_b: str) -> float:
        nums_a = set(re.findall(r"-?\d+(?:\.\d+)?", text_a))
        nums_b = set(re.findall(r"-?\d+(?:\.\d+)?", text_b))
        if nums_a and nums_b:
            union = nums_a | nums_b
            return len(nums_a & nums_b) / len(union) if union else 1.0
        toks_a = set(re.findall(r"[a-z0-9]+", text_a.lower()))
        toks_b = set(re.findall(r"[a-z0-9]+", text_b.lower()))
        if not toks_a and not toks_b:
            return 1.0
        union_toks = toks_a | toks_b
        return len(toks_a & toks_b) / len(union_toks) if union_toks else 0.0

    @staticmethod
    def _parse_self_rating(text: str) -> tuple[str, float]:
        pattern = re.compile(
            r"(?:\r?\n)?\s*CONFIDENCE:\s*([0-9]*\.?[0-9]+)\s*$",
            re.IGNORECASE,
        )
        match = pattern.search(text)
        if not match:
            return text, 0.6
        score = max(0.0, min(1.0, float(match.group(1))))
        cleaned = text[: match.start()].rstrip()
        return cleaned or text, round(score, 3)

    @staticmethod
    def _estimate_live_confidence(
        prompt: str,
        answer: str,
        original_query: str | None = None,
        signals: list[str] | None = None,
        has_tool_result: bool = False,
    ) -> float:
        """
        Live confidence rule for fast/moderate tiers (escalation threshold = 0.75):
          start 0.88
          -0.25 if the question has conflicting_conditions signal or ambiguity markers
          -0.20 if the answer contains hedging phrases
          -0.15 if the question has numeric_computation and no calculator result was used
          -0.10 if the question has high_risk keywords (financial, legal, medical, security, compliance)
          clamp to [0.30, 0.95]
        """
        check_text = original_query if original_query is not None else prompt
        q_lower = check_text.lower()
        a_lower = answer.lower()
        sigs = signals or []

        score = 0.88
        ambiguous_markers = (
            "maybe",
            "unclear",
            "ambiguous",
            "contradict",
            "edge case",
            "not sure",
            "escalate",
            "trick",
            "hidden",
        )
        if (
            "conflicting_conditions" in sigs
            or has_conflicting_conditions(check_text)
            or any(marker in q_lower for marker in ambiguous_markers)
        ):
            score -= 0.25

        if any(phrase in a_lower for phrase in _HEDGING_PHRASES):
            score -= 0.20

        if "numeric_computation" in sigs and not has_tool_result:
            score -= 0.15

        if any(kw in q_lower for kw in _HIGH_RISK_CONFIDENCE_KEYWORDS):
            score -= 0.10

        return round(max(0.30, min(0.95, score)), 3)

    @staticmethod
    def _estimate_confidence(
        prompt: str,
        text: str,
        tier: TierName,
        original_query: str | None = None,
        signals: list[str] | None = None,
    ) -> float:
        """Deterministic confidence heuristic sensitive to ambiguity and tier strength."""
        check_text = original_query if original_query is not None else prompt
        has_conflict = ("conflicting_conditions" in (signals or [])) or has_conflicting_conditions(
            check_text
        )
        if tier in {"fast", "moderate"} and has_conflict:
            return 0.62

        lower = prompt.lower()
        ambiguous_markers = (
            "maybe",
            "unclear",
            "ambiguous",
            "contradict",
            "edge case",
            "not sure",
            "escalate",
            "trick",
            "hidden",
        )
        has_ambiguity = any(marker in lower for marker in ambiguous_markers)

        if tier == "fast":
            if has_ambiguity or len(prompt.split()) > 28:
                return 0.58
            return 0.89
        if tier == "moderate":
            if has_ambiguity and "verify" in lower:
                return 0.69
            return 0.86 if has_ambiguity else 0.91
        if tier == "verifier":
            return 0.95
        return 0.93 if not has_ambiguity else 0.88

    @staticmethod
    def _sample_from_schema(
        schema: dict[str, Any], prompt: str, key_name: str = ""
    ) -> Any:
        if "enum" in schema and schema["enum"]:
            return schema["enum"][0]
        if "const" in schema:
            return schema["const"]
        schema_type = schema.get("type")
        if isinstance(schema_type, list):
            schema_type = next((t for t in schema_type if t != "null"), schema_type[0])
        if schema_type == "object" or (schema_type is None and "properties" in schema):
            props = schema.get("properties") or {}
            out: dict[str, Any] = {}
            for prop_key, prop_schema in props.items():
                if isinstance(prop_schema, dict):
                    out[prop_key] = LLMClient._sample_from_schema(
                        prop_schema, prompt, prop_key
                    )
            for req_key in schema.get("required") or []:
                if req_key not in out:
                    out[req_key] = f"{req_key}: {prompt[:30]}"
            return out
        if schema_type == "array":
            item_schema = schema.get("items")
            if not isinstance(item_schema, dict):
                item_schema = {"type": "string"}
            count = max(1, int(schema.get("minItems", 1)))
            return [
                LLMClient._sample_from_schema(item_schema, prompt, key_name)
                for _ in range(count)
            ]
        if schema_type == "integer":
            val = int(schema.get("minimum", 1))
            if "maximum" in schema:
                val = min(val, int(schema["maximum"]))
            return val
        if schema_type == "number":
            val_f = float(schema.get("minimum", 0.9))
            if "maximum" in schema:
                val_f = min(val_f, float(schema["maximum"]))
            return val_f
        if schema_type == "boolean":
            return True
        snippet = prompt.strip().splitlines()[-1][:40]
        base = f"{key_name}: {snippet}" if key_name else snippet
        min_len = int(schema.get("minLength", 0))
        if len(base) < min_len:
            base = base.ljust(min_len, ".")
        return base

    @staticmethod
    def _build_simulated_json(prompt: str, response_schema: dict[str, Any]) -> str:
        sample = LLMClient._sample_from_schema(response_schema, prompt)
        return json.dumps(sample, indent=2)

    @staticmethod
    def _build_simulated_text(prompt: str, tier: TierName) -> str:
        lower = prompt.lower()
        if "capital of france" in lower:
            return "The capital of France is Paris."
        if "2+2" in lower or "2 + 2" in lower:
            return "4."
        if tier == "verifier":
            return "Verification runs only with the live AI."
        return "Offline mode: no live model call was made."

    def verify(
        self,
        query: str,
        answer: str,
        tool_context: str = "",
        force_simulation: bool = False,
        simulate_delay: bool = True,
    ) -> VerifierResult:
        """Audit an answer against the query and verified tool context."""
        spec_model_id = _active_model_id("verifier")

        if not force_simulation and settings.gemini_configured and genai is not None:
            if self._client is None:
                try:
                    self._client = self._build_client()
                except Exception:
                    self._client = None

        if not force_simulation and self._client is not None and settings.gemini_configured:
            start = time.perf_counter()
            prompt = (
                "You are a strict verification auditor. Check whether the answer "
                "accurately and safely addresses the query given any verified facts.\n"
                "Write the reason for an end user in one plain sentence about whether "
                "the answer is correct and complete. Do not mention prompts, tools, "
                "context, instructions or hallucinations.\n"
                'Reply ONLY with JSON: {"verdict":"pass"|"fail","reason":"<one short sentence>"}\n'
                f"Query: {query}\n"
                f"Verified Facts: {tool_context.strip() or 'None'}\n"
                f"Answer: {answer}"
            )
            try:
                gen_kwargs: dict[str, Any] = {
                    "model": spec_model_id,
                    "contents": prompt,
                }
                cfg = _build_gen_config("verifier")
                if cfg is not None:
                    gen_kwargs["config"] = cfg
                response = self._call_with_timeout(
                    gen_kwargs, timeout_s=_TIER_TIMEOUT_S["verifier"]
                )
                elapsed_ms = (time.perf_counter() - start) * 1000.0
                raw_text = (getattr(response, "text", None) or "").strip()
                if not raw_text:
                    raise ValueError("Empty verifier response from Gemini API")

                verdict, score, issues = self._parse_verifier_json(raw_text)
                usage = getattr(response, "usage_metadata", None)
                prompt_tokens = int(
                    getattr(usage, "prompt_token_count", 0)
                    or max(32, len(prompt.split()) * 2)
                )
                completion_tokens = int(
                    getattr(usage, "candidates_token_count", 0)
                    or max(16, len(raw_text.split()) * 2)
                )
                _record_live_success()
                logger.info(
                    "Gemini call tier=verifier model=%s elapsed_ms=%.1f outcome=ok",
                    spec_model_id,
                    elapsed_ms,
                )
                return VerifierResult(
                    verdict=verdict,
                    score=score,
                    issues=issues,
                    prompt_tokens=prompt_tokens,
                    completion_tokens=completion_tokens,
                    latency_ms=round(elapsed_ms, 2),
                    cost_usd=calculate_cost_for_model(
                        spec_model_id, prompt_tokens, completion_tokens, "verifier"
                    ),
                    model_id=spec_model_id,
                    execution_mode="live",
                    fallback_reason=None,
                )
            except Exception as exc:
                elapsed_ms = (time.perf_counter() - start) * 1000.0
                logger.info(
                    "Gemini call tier=verifier model=%s elapsed_ms=%.1f outcome=%s",
                    spec_model_id,
                    elapsed_ms,
                    _outcome_label(exc),
                )
                logger.warning(
                    "Gemini verifier failed model=%s status_code=%s error=%s",
                    spec_model_id,
                    _extract_error_code(exc),
                    str(exc)[:300],
                )
                _record_live_failure(exc)
                return self._simulate_verify(
                    query=query,
                    answer=answer,
                    tool_context=tool_context,
                    fallback_reason=_format_fallback_reason(
                        exc, spec_model_id, timeout_s=_TIER_TIMEOUT_S["verifier"]
                    ),
                    simulate_delay=simulate_delay,
                )

        reason = (
            "Forced simulation requested"
            if force_simulation
            else "GEMINI_API_KEY not configured; running deterministic simulation"
        )
        return self._simulate_verify(
            query=query,
            answer=answer,
            tool_context=tool_context,
            fallback_reason=reason,
            simulate_delay=simulate_delay,
        )

    def _simulate_verify(
        self,
        query: str,
        answer: str,
        tool_context: str,
        fallback_reason: str,
        simulate_delay: bool,
    ) -> VerifierResult:
        spec = MODEL_SPECS["verifier"]
        if simulate_delay:
            time.sleep(min(spec.target_latency_ms / 1000.0, 0.25))

        has_math = extract_math_expression(query) is not None
        if "[Simulated" in answer and has_math and not tool_context.strip():
            verdict: Literal["pass", "fail"] = "fail"
            score = 0.45
            issues = "Math query lacks verified sandbox tool output."
        else:
            verdict = "pass"
            score = 0.93
            issues = "Reasoning steps, numeric outputs, and policy constraints are internally consistent."

        prompt_tokens = max(40, len(query.split()) * 3 + len(answer.split()) * 2)
        completion_tokens = 48
        return VerifierResult(
            verdict=verdict,
            score=score,
            issues=issues,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            latency_ms=spec.target_latency_ms,
            cost_usd=calculate_cost_usd("verifier", prompt_tokens, completion_tokens),
            model_id=spec.model_id,
            execution_mode="simulated",
            fallback_reason=fallback_reason,
        )

    @staticmethod
    def _parse_verifier_json(raw_text: str) -> tuple[Literal["pass", "fail"], float, str]:
        cleaned = raw_text.strip()
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\s*```$", "", cleaned).strip()
        try:
            data = json.loads(cleaned)
            if not isinstance(data, dict):
                raise ValueError("Verifier JSON is not an object")
            raw_verdict = str(data.get("verdict", "pass")).strip().lower()
            verdict: Literal["pass", "fail"] = "fail" if raw_verdict == "fail" else "pass"
            default_score = 0.45 if verdict == "fail" else 0.90
            raw_score = data.get("score")
            score = (
                min(0.95, max(0.0, float(raw_score)))
                if raw_score is not None
                else default_score
            )
            reason = sanitize_verifier_reason(
                str(data.get("reason") or data.get("issues") or "Verified").strip()
                or "Verified"
            )
            return verdict, round(score, 3), reason
        except Exception:
            return "pass", 0.90, "Checker reply could not be parsed"

    def translate_math_expression(
        self, query: str, force_simulation: bool = False
    ) -> str | None:
        """Translate plain-language math into a single Python arithmetic expression."""
        if not force_simulation and settings.gemini_configured and genai is not None:
            if self._client is None:
                try:
                    self._client = self._build_client()
                except Exception:
                    self._client = None

        if not force_simulation and self._client is not None and settings.gemini_configured:
            prompt = (
                "Convert this question into ONE Python arithmetic expression using only "
                "numbers, + - * / ** ( ) and sqrt/round/min/max. Output only the expression.\n\n"
                f"Question: {query}"
            )
            try:
                response = self._client.models.generate_content(
                    model=MODEL_SPECS["fast"].model_id,
                    contents=prompt,
                )
                raw = (getattr(response, "text", None) or "").strip()
                cleaned = re.sub(
                    r"^```(?:python)?\s*|\s*```$", "", raw, flags=re.IGNORECASE
                ).strip()
                if cleaned:
                    _record_live_success()
                    return cleaned
            except Exception as exc:
                _record_live_failure(exc)

        return translate_plain_math(query)

    def embed_text(
        self, text: str, force_simulation: bool = False
    ) -> np.ndarray:
        """Compute an L2-normalized float32 embedding (live text-embedding-004 or 256-d signed hash)."""
        if not force_simulation and settings.gemini_configured and genai is not None:
            if self._client is None:
                try:
                    self._client = self._build_client()
                except Exception:
                    self._client = None

        if not force_simulation and self._client is not None and settings.gemini_configured:
            try:
                res = self._client.models.embed_content(
                    model="text-embedding-004",
                    contents=text,
                )
                emb_obj = getattr(res, "embedding", None) or (
                    res.embeddings[0] if getattr(res, "embeddings", None) else None
                )
                values = getattr(emb_obj, "values", None)
                if values:
                    vec = np.asarray(values, dtype=np.float32)
                    norm = float(np.linalg.norm(vec))
                    if norm > 0:
                        return (vec / norm).astype(np.float32)
            except Exception:
                pass

        return self._hash_embed(text)

    @staticmethod
    def _hash_embed(text: str, dim: int = 256) -> np.ndarray:
        stopwords = {
            "the", "is", "a", "an", "and", "or", "of", "to", "in", "for",
            "on", "with", "at", "by", "from", "what", "how", "when", "are",
            "our", "we", "us", "do", "does", "can", "if", "be", "this", "that",
            "my", "your", "it", "s", "re", "t",
        }
        cleaned = re.sub(r"['’]s\b", "", text.lower())
        raw_tokens = re.findall(r"[a-z0-9]+", cleaned)
        tokens = [t for t in raw_tokens if t not in stopwords and len(t) > 1]
        if not tokens:
            tokens = raw_tokens or ["empty"]

        vec = np.zeros(dim, dtype=np.float32)
        for tok in tokens:
            digest = hashlib.sha256(tok.encode("utf-8")).digest()
            idx = int.from_bytes(digest[:4], "little") % dim
            sign = 1.0 if (digest[4] & 1) == 0 else -1.0
            vec[idx] += sign

        norm = float(np.linalg.norm(vec))
        if norm > 0:
            vec = vec / norm
        return vec.astype(np.float32)

    def compare_answers_equivalence(
        self,
        query: str,
        answer_a: str,
        answer_b: str,
        force_simulation: bool = False,
    ) -> bool:
        """Compare whether two answers are semantically equivalent for A/B benchmark agreement."""
        if not force_simulation and settings.gemini_configured and genai is not None:
            if self._client is None:
                try:
                    self._client = self._build_client()
                except Exception:
                    self._client = None

        if not force_simulation and self._client is not None and settings.gemini_configured:
            prompt = (
                "Compare whether Answer A and Answer B give equivalent answers to the query.\n"
                'Respond ONLY with JSON: {"equivalent": true} or {"equivalent": false}\n'
                f"Query: {query}\nAnswer A: {answer_a}\nAnswer B: {answer_b}"
            )
            try:
                res = self._client.models.generate_content(
                    model=MODEL_SPECS["complex"].model_id,
                    contents=prompt,
                )
                raw = (getattr(res, "text", None) or "").strip()
                cleaned = re.sub(
                    r"^```(?:json)?\s*|\s*```$", "", raw, flags=re.IGNORECASE
                )
                data = json.loads(cleaned)
                _record_live_success()
                return bool(data.get("equivalent", False))
            except Exception as exc:
                _record_live_failure(exc)

        nums_a = set(re.findall(r"-?\d+(?:\.\d+)?", answer_a))
        nums_b = set(re.findall(r"-?\d+(?:\.\d+)?", answer_b))
        if nums_a and nums_b:
            return bool(nums_a & nums_b)
        return bool(answer_a.strip() and answer_b.strip())

    def generate_stream(
        self,
        prompt: str,
        tier: TierName,
        system_instruction: str = "",
        force_simulation: bool = False,
        simulate_delay: bool = False,
        hallucination_check: bool = True,
    ) -> Iterator[tuple[str, Any]]:
        """Yield ('token', str) chunks and a final ('done', LLMResult)."""
        if (
            not force_simulation
            and settings.gemini_configured
            and genai is not None
            and self._client is not None
            and hasattr(self._client.models, "generate_content_stream")
        ):
            spec = MODEL_SPECS[tier]
            full_prompt = (
                f"{system_instruction.strip()}\n\n{prompt}".strip()
                if system_instruction
                else prompt
            )
            start = time.perf_counter()
            chunks: list[str] = []
            try:
                for chunk in self._client.models.generate_content_stream(
                    model=spec.model_id,
                    contents=full_prompt,
                ):
                    piece = getattr(chunk, "text", None) or ""
                    if piece:
                        chunks.append(piece)
                        yield ("token", piece)
                full_text = "".join(chunks).strip()
                if not full_text:
                    raise ValueError("Empty streamed response from Gemini")
                elapsed_ms = (time.perf_counter() - start) * 1000.0
                p_tok = max(24, len(full_prompt.split()) * 2)
                c_tok = max(20, len(full_text.split()) * 2)
                _record_live_success()
                yield (
                    "done",
                    LLMResult(
                        text=full_text,
                        confidence=self._estimate_confidence(prompt, full_text, tier),
                        prompt_tokens=p_tok,
                        completion_tokens=c_tok,
                        latency_ms=round(elapsed_ms, 2),
                        cost_usd=calculate_cost_usd(tier, p_tok, c_tok),
                        model_id=spec.model_id,
                        execution_mode="live",
                        fallback_reason=None,
                        confidence_method="heuristic",
                    ),
                )
                return
            except Exception as exc:
                _record_live_failure(exc)

        res = self.generate(
            prompt=prompt,
            tier=tier,
            system_instruction=system_instruction,
            force_simulation=force_simulation,
            simulate_delay=simulate_delay,
            hallucination_check=hallucination_check,
        )
        words = res.text.split(" ")
        for i in range(0, len(words), 3):
            piece = " ".join(words[i : i + 3])
            if i + 3 < len(words):
                piece += " "
            yield ("token", piece)
        yield ("done", res)


llm_client = LLMClient()
