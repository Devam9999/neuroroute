"""Deterministic simulated provider fallback."""

from __future__ import annotations

import hashlib
import time

from providers.base import RawResult


class SimulatedProvider:
    """Deterministic local simulation provider."""

    def generate(
        self,
        model: str,
        prompt: str,
        system: str = "",
        temperature: float = 0.2,
        target_latency_ms: float = 115.0,
        simulate_delay: bool = False,
    ) -> RawResult:
        digest = int(hashlib.sha256(f"{model}:{prompt}".encode("utf-8")).hexdigest()[:8], 16)
        jitter = ((digest % 25) - 12) / 100.0
        latency_ms = max(45.0, round(target_latency_ms * (1.0 + jitter), 2))
        if simulate_delay:
            time.sleep(min(latency_ms / 1000.0, 0.15))

        word_count = max(8, len(prompt.split()))
        p_tok = word_count * 3
        c_tok = 40 + (digest % 40)
        lower = prompt.lower()
        if "capital of france" in lower:
            text = "The capital of France is Paris."
        elif "2+2" in lower or "2 + 2" in lower:
            text = "4."
        else:
            text = f"[Simulated {model}] Processed '{prompt[:90]}'."

        return RawResult(
            text=text,
            prompt_tokens=p_tok,
            completion_tokens=c_tok,
            latency_ms=latency_ms,
            model_id=model,
            provider="simulated",
            execution_mode="simulated",
        )
