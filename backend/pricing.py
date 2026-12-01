"""Model pricing, latency targets, and Fixed Heavy baseline constants."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

TierName = Literal["fast", "moderate", "complex", "verifier"]


@dataclass(frozen=True)
class ModelSpec:
    """Pricing and performance specification for a model tier."""

    tier: TierName
    model_id: str
    display_name: str
    input_cost_per_1k: float
    output_cost_per_1k: float
    target_latency_ms: float


MODEL_SPECS: dict[TierName, ModelSpec] = {
    "fast": ModelSpec(
        tier="fast",
        model_id="gemini-2.5-flash-lite",
        display_name="Gemini 2.5 Flash-Lite",
        input_cost_per_1k=0.000075,
        output_cost_per_1k=0.000300,
        target_latency_ms=115.0,
    ),
    "moderate": ModelSpec(
        tier="moderate",
        model_id="gemini-2.5-flash",
        display_name="Gemini 2.5 Flash",
        input_cost_per_1k=0.000150,
        output_cost_per_1k=0.000600,
        target_latency_ms=480.0,
    ),
    "complex": ModelSpec(
        tier="complex",
        model_id="gemini-2.5-pro",
        display_name="Gemini 2.5 Pro",
        input_cost_per_1k=0.001250,
        output_cost_per_1k=0.005000,
        target_latency_ms=1450.0,
    ),
    "verifier": ModelSpec(
        tier="verifier",
        model_id="gemini-2.5-flash",
        display_name="Gemini 2.5 Flash (Verifier)",
        input_cost_per_1k=0.000150,
        output_cost_per_1k=0.000600,
        target_latency_ms=340.0,
    ),
}

# Fixed Heavy Pipeline baseline: always runs Complex model + Verifier pass
FIXED_HEAVY_BASELINE_PROMPT_TOKENS = 950
FIXED_HEAVY_BASELINE_COMPLETION_TOKENS = 420
FIXED_HEAVY_BASELINE_LATENCY_MS = (
    MODEL_SPECS["complex"].target_latency_ms + MODEL_SPECS["verifier"].target_latency_ms
)


def calculate_cost_usd(
    tier: TierName, prompt_tokens: int, completion_tokens: int
) -> float:
    """Compute USD cost for a tier given prompt and completion token counts."""
    spec = MODEL_SPECS[tier]
    cost = (prompt_tokens / 1000.0) * spec.input_cost_per_1k + (
        completion_tokens / 1000.0
    ) * spec.output_cost_per_1k
    return round(cost, 8)


def fixed_heavy_baseline_cost_usd(
    prompt_tokens: int = FIXED_HEAVY_BASELINE_PROMPT_TOKENS,
    completion_tokens: int = FIXED_HEAVY_BASELINE_COMPLETION_TOKENS,
) -> float:
    """Compute the baseline cost of running every query through the Fixed Heavy Pipeline."""
    complex_cost = calculate_cost_usd("complex", prompt_tokens, completion_tokens)
    verifier_cost = calculate_cost_usd(
        "verifier",
        prompt_tokens + completion_tokens,
        max(120, completion_tokens // 3),
    )
    return round(complex_cost + verifier_cost, 8)
