"""Google Gemini provider implementation."""

from __future__ import annotations

import time

from config import settings
from providers.base import RawResult

try:
    from google import genai
    from google.genai import types as genai_types
except ImportError:  # pragma: no cover
    genai = None  # type: ignore[assignment]
    genai_types = None  # type: ignore[assignment]


class GeminiProvider:
    """Provider backed by the Google GenAI SDK."""

    def generate(
        self, model: str, prompt: str, system: str = "", temperature: float = 0.2
    ) -> RawResult:
        if not settings.gemini_configured or genai is None:
            raise RuntimeError("Gemini API key not configured")

        timeout_ms = max(1000, int(settings.llm_timeout_s * 1000))
        client = (
            genai.Client(
                api_key=settings.gemini_api_key,
                http_options=genai_types.HttpOptions(timeout=timeout_ms),
            )
            if genai_types is not None and hasattr(genai_types, "HttpOptions")
            else genai.Client(api_key=settings.gemini_api_key)
        )
        full_prompt = f"{system.strip()}\n\n{prompt}".strip() if system else prompt
        start = time.perf_counter()
        response = client.models.generate_content(model=model, contents=full_prompt)
        elapsed_ms = (time.perf_counter() - start) * 1000.0
        text = (getattr(response, "text", None) or "").strip()
        if not text:
            raise ValueError("Empty response from Gemini")
        usage = getattr(response, "usage_metadata", None)
        p_tok = int(
            getattr(usage, "prompt_token_count", 0) or max(24, len(full_prompt.split()) * 2)
        )
        c_tok = int(
            getattr(usage, "candidates_token_count", 0) or max(20, len(text.split()) * 2)
        )
        return RawResult(
            text=text,
            prompt_tokens=p_tok,
            completion_tokens=c_tok,
            latency_ms=round(elapsed_ms, 2),
            model_id=model,
            provider="gemini",
            execution_mode="live",
        )
