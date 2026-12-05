"""Provider protocol and normalized raw result dataclass."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, Protocol


@dataclass(frozen=True)
class RawResult:
    """Normalized output returned by any concrete Provider implementation."""

    text: str
    prompt_tokens: int
    completion_tokens: int
    latency_ms: float
    model_id: str
    provider: str
    execution_mode: Literal["live", "simulated"] = "live"


class Provider(Protocol):
    """Protocol for LLM providers (Gemini, OpenAI-compatible, Simulated)."""

    def generate(
        self, model: str, prompt: str, system: str = "", temperature: float = 0.2
    ) -> RawResult: ...
