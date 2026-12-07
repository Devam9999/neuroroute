"""Model pricing, latency targets, and Fixed Heavy baseline constants."""
# Verify against https://ai.google.dev/pricing before demo.

from __future__ import annotations

from dataclasses import dataclass
import json
import os
from pathlib import Path
from typing import Literal

from config import BASE_DIR, Settings, settings

TierName = Literal["fast", "moderate", "complex", "verifier"]

PRICING_JSON_PATH = BASE_DIR / "data" / "pricing.json"

# approximate - verify on the Gemini pricing page
_TIER_DEFAULTS: dict[TierName, tuple[str, float, float, float]] = {
    "fast": ("Gemini 3.5 Flash-Lite", 0.000075, 0.000300, 115.0),
    "moderate": ("Gemini 3.5 Flash", 0.000150, 0.000600, 560.0),
    "complex": ("Gemini 3.5 Flash", 0.000150, 0.000600, 560.0),
    "verifier": ("Gemini 3.5 Flash (Verifier)", 0.000150, 0.000600, 550.0),
}


@dataclass(frozen=True)
class ModelSpec:
    """Pricing and performance specification for a model tier."""

    tier: TierName
    model_id: str
    display_name: str
    input_cost_per_1k: float
    output_cost_per_1k: float
    target_latency_ms: float


def load_pricing_table(path: Path = PRICING_JSON_PATH) -> dict[str, dict[str, float]]:
    """Load per-model pricing and target latency from pricing.json."""
    if not path.exists():
        return {}
    raw = json.loads(path.read_text(encoding="utf-8"))
    entries = raw.get("models", []) if isinstance(raw, dict) else raw
    table: dict[str, dict[str, float]] = {}
    for entry in entries:
        model_id = str(entry["model_id"])
        table[model_id] = {
            "input_cost_per_1k": float(entry["input_per_1m_usd"]) / 1000.0,
            "output_cost_per_1k": float(entry["output_per_1m_usd"]) / 1000.0,
            "target_latency_ms": float(entry["target_latency_ms"]),
        }
    return table


def build_model_specs(
    cfg: Settings = settings, pricing_table: dict[str, dict[str, float]] | None = None
) -> dict[TierName, ModelSpec]:
    """Construct tier ModelSpecs from Settings model IDs and loaded pricing.json."""
    table = pricing_table if pricing_table is not None else load_pricing_table()
    tier_ids: dict[TierName, str] = {
        "fast": cfg.model_fast,
        "moderate": cfg.model_moderate,
        "complex": cfg.model_complex,
        "verifier": cfg.model_verifier,
    }
    specs: dict[TierName, ModelSpec] = {}
    for tier, model_id in tier_ids.items():
        default_name, def_in, def_out, def_lat = _TIER_DEFAULTS[tier]
        row = table.get(model_id)
        specs[tier] = ModelSpec(
            tier=tier,
            model_id=model_id,
            display_name=default_name if model_id == table.get(model_id, {}).get("model_id", model_id) else model_id,
            input_cost_per_1k=row["input_cost_per_1k"] if row else def_in,
            output_cost_per_1k=row["output_cost_per_1k"] if row else def_out,
            target_latency_ms=(
                550.0
                if tier == "verifier" and "flash" in model_id and "lite" not in model_id
                else (row["target_latency_ms"] if row else def_lat)
            ),
        )
    return specs


MODEL_SPECS: dict[TierName, ModelSpec] = build_model_specs()
_PRICING_TABLE_CACHE: dict[str, dict[str, float]] = load_pricing_table()

_TIER_ENV_VAR: dict[TierName, str] = {
    "fast": "MODEL_FAST",
    "moderate": "MODEL_MODERATE",
    "complex": "MODEL_COMPLEX",
    "verifier": "MODEL_VERIFIER",
}


_DISPLAY_NAMES: dict[str, str] = {
    "gemini-3.5-flash-lite": "Gemini 3.5 Flash-Lite",
    "gemini-3.5-flash": "Gemini 3.5 Flash",
    "gemini-3.8-flash": "Gemini 3.8 Flash",
    "gemini-2.5-flash-lite": "Gemini 2.5 Flash-Lite",
    "gemini-2.5-flash": "Gemini 2.5 Flash",
    "gemini-2.5-pro": "Gemini 2.5 Pro",
}


def get_model_spec(tier: TierName) -> ModelSpec:
    """Return the active ModelSpec for a tier, honoring live MODEL_* env overrides."""
    base = MODEL_SPECS[tier]
    env_model = os.getenv(_TIER_ENV_VAR[tier], "").strip()
    if not env_model or env_model == base.model_id:
        return base
    row = _PRICING_TABLE_CACHE.get(env_model)
    return ModelSpec(
        tier=tier,
        model_id=env_model,
        display_name=_DISPLAY_NAMES.get(env_model, env_model),
        input_cost_per_1k=row["input_cost_per_1k"] if row else base.input_cost_per_1k,
        output_cost_per_1k=row["output_cost_per_1k"] if row else base.output_cost_per_1k,
        target_latency_ms=row["target_latency_ms"] if row else base.target_latency_ms,
    )


def calculate_cost_for_model(
    model_id: str, prompt_tokens: int, completion_tokens: int, fallback_tier: TierName
) -> float:
    """Compute USD cost using the pricing row for the specific model_id used."""
    row = _PRICING_TABLE_CACHE.get(model_id)
    if row is not None:
        cost = (prompt_tokens / 1000.0) * row["input_cost_per_1k"] + (
            completion_tokens / 1000.0
        ) * row["output_cost_per_1k"]
        return round(cost, 8)
    return calculate_cost_usd(fallback_tier, prompt_tokens, completion_tokens)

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
    spec = get_model_spec(tier)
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
