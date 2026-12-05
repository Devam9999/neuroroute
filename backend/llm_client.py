"""Gemini LLM client with deterministic, realistic simulation fallback."""

from __future__ import annotations

import hashlib
import time
from dataclasses import dataclass

from config import settings
from pricing import MODEL_SPECS, TierName, calculate_cost_usd
from schemas import ExecutionMode

try:
    from google import genai
except ImportError:  # pragma: no cover - handled gracefully in fallback
    genai = None  # type: ignore[assignment]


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


class LLMClient:
    """Dual-mode Gemini client that never crashes when API key is missing or fails."""

    def __init__(self) -> None:
        self._client = None
        if settings.gemini_configured and genai is not None:
            try:
                self._client = genai.Client(api_key=settings.gemini_api_key)
            except Exception:
                self._client = None

    def generate(
        self,
        prompt: str,
        tier: TierName,
        system_instruction: str = "",
        force_simulation: bool = False,
        simulate_delay: bool = True,
    ) -> LLMResult:
        """Execute inference via Gemini API or fall back to deterministic simulation."""
        spec = MODEL_SPECS[tier]

        if not force_simulation and settings.gemini_configured and genai is not None:
            if self._client is None:
                try:
                    self._client = genai.Client(api_key=settings.gemini_api_key)
                except Exception:
                    self._client = None

        if not force_simulation and self._client is not None and settings.gemini_configured:
            start = time.perf_counter()
            try:
                full_prompt = (
                    f"{system_instruction.strip()}\n\n{prompt}".strip()
                    if system_instruction
                    else prompt
                )
                response = self._client.models.generate_content(
                    model=spec.model_id,
                    contents=full_prompt,
                )
                elapsed_ms = (time.perf_counter() - start) * 1000.0
                text = (getattr(response, "text", None) or "").strip()
                if not text:
                    raise ValueError("Empty response from Gemini API")

                usage = getattr(response, "usage_metadata", None)
                prompt_tokens = int(
                    getattr(usage, "prompt_token_count", 0)
                    or max(24, len(full_prompt.split()) * 2)
                )
                completion_tokens = int(
                    getattr(usage, "candidates_token_count", 0)
                    or max(20, len(text.split()) * 2)
                )
                confidence = self._estimate_confidence(prompt, text, tier)
                return LLMResult(
                    text=text,
                    confidence=confidence,
                    prompt_tokens=prompt_tokens,
                    completion_tokens=completion_tokens,
                    latency_ms=round(elapsed_ms, 2),
                    cost_usd=calculate_cost_usd(tier, prompt_tokens, completion_tokens),
                    model_id=spec.model_id,
                    execution_mode="live",
                    fallback_reason=None,
                )
            except Exception as exc:
                return self._simulate(
                    prompt=prompt,
                    tier=tier,
                    fallback_reason=f"Gemini fallback: {type(exc).__name__}",
                    simulate_delay=simulate_delay,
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
        )

    def _simulate(
        self,
        prompt: str,
        tier: TierName,
        fallback_reason: str,
        simulate_delay: bool,
    ) -> LLMResult:
        """Deterministic, realistic simulation calibrated to each tier's latency/cost."""
        spec = MODEL_SPECS[tier]
        digest = int(hashlib.sha256(f"{tier}:{prompt}".encode("utf-8")).hexdigest()[:8], 16)
        jitter = ((digest % 25) - 12) / 100.0  # -0.12 to +0.12
        simulated_latency = max(45.0, round(spec.target_latency_ms * (1.0 + jitter), 2))

        if simulate_delay:
            # Cap real sleep slightly for snappy UX while reporting realistic calibrated latency
            time.sleep(min(simulated_latency / 1000.0, 0.35 if tier != "fast" else 0.115))

        word_count = max(8, len(prompt.split()))
        prompt_tokens = word_count * (2 if tier == "fast" else 5 if tier == "moderate" else 8)
        completion_tokens = (
            36 + (digest % 28)
            if tier == "fast"
            else 140 + (digest % 80)
            if tier == "moderate"
            else 260 + (digest % 120)
        )

        text = self._build_simulated_text(prompt, tier)
        confidence = self._estimate_confidence(prompt, text, tier)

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
        )

    @staticmethod
    def _estimate_confidence(prompt: str, text: str, tier: TierName) -> float:
        """Deterministic confidence heuristic sensitive to ambiguity and tier strength."""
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
    def _build_simulated_text(prompt: str, tier: TierName) -> str:
        lower = prompt.lower()
        if "capital of france" in lower:
            return "The capital of France is Paris."
        if "2+2" in lower or "2 + 2" in lower:
            return "4."
        if tier == "fast":
            return (
                f"[Simulated {MODEL_SPECS[tier].display_name}] Concise response: "
                f"Processed '{prompt[:90]}' via the low-latency Fast Path."
            )
        if tier == "moderate":
            return (
                f"[Simulated {MODEL_SPECS[tier].display_name}] Grounded synthesis: "
                f"Using retrieved local policy context for '{prompt[:90]}', the relevant "
                "rules and thresholds have been applied."
            )
        if tier == "verifier":
            return (
                "Verification passed: Reasoning steps, numeric outputs, and policy "
                "constraints are internally consistent."
            )
        return (
            f"[Simulated {MODEL_SPECS[tier].display_name}] Multi-step analysis: "
            f"Evaluated '{prompt[:90]}' with structured reasoning and verification checks."
        )


llm_client = LLMClient()
