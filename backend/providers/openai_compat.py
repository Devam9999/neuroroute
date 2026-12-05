"""OpenAI-compatible HTTP provider (supports OpenAI, Ollama, and vLLM)."""

from __future__ import annotations

import os
import time

import httpx

from config import settings
from providers.base import RawResult


class OpenAICompatProvider:
    """Provider calling any OpenAI-compatible /v1/chat/completions endpoint."""

    def __init__(
        self,
        base_url: str | None = None,
        api_key: str | None = None,
    ) -> None:
        self.base_url = (base_url or os.getenv("OPENAI_BASE_URL", "")).strip().rstrip("/")
        self.api_key = (api_key or os.getenv("OPENAI_API_KEY", "")).strip()

    def generate(
        self, model: str, prompt: str, system: str = "", temperature: float = 0.2
    ) -> RawResult:
        if not self.base_url:
            raise RuntimeError("OPENAI_BASE_URL not configured")

        messages = []
        if system.strip():
            messages.append({"role": "system", "content": system.strip()})
        messages.append({"role": "user", "content": prompt})

        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"

        start = time.perf_counter()
        resp = httpx.post(
            f"{self.base_url}/chat/completions",
            json={"model": model, "messages": messages, "temperature": temperature},
            headers=headers,
            timeout=settings.llm_timeout_s,
        )
        resp.raise_for_status()
        data = resp.json()
        elapsed_ms = (time.perf_counter() - start) * 1000.0

        choices = data.get("choices") or []
        text = str(choices[0]["message"]["content"]).strip() if choices else ""
        if not text:
            raise ValueError("Empty response from OpenAI-compatible provider")
        usage = data.get("usage") or {}
        p_tok = int(usage.get("prompt_tokens") or max(24, len(prompt.split()) * 2))
        c_tok = int(usage.get("completion_tokens") or max(20, len(text.split()) * 2))
        return RawResult(
            text=text,
            prompt_tokens=p_tok,
            completion_tokens=c_tok,
            latency_ms=round(elapsed_ms, 2),
            model_id=model,
            provider="openai_compat",
            execution_mode="live",
        )
