"""Multi-provider model registry with rolling health tracking and tier failover."""

from __future__ import annotations

from collections import defaultdict, deque
from dataclasses import dataclass
from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any

import numpy as np

from config import BASE_DIR
from database import db_session
from providers.base import Provider, RawResult
from providers.gemini import GeminiProvider
from providers.openai_compat import OpenAICompatProvider
from providers.simulated import SimulatedProvider

MODELS_JSON_PATH = BASE_DIR / "data" / "models.json"


@dataclass(frozen=True)
class RegisteredModel:
    id: str
    provider: str
    tier: str
    input_per_1m_usd: float
    output_per_1m_usd: float
    target_latency_ms: float
    enabled: bool = True

    @property
    def total_price_score(self) -> float:
        return self.input_per_1m_usd + self.output_per_1m_usd


class ProviderRegistry:
    """Selects cheapest healthy model per tier and fails over on provider errors."""

    def __init__(self, models_path: Path = MODELS_JSON_PATH) -> None:
        self.models_path = models_path
        self._outcomes: dict[str, deque[int]] = defaultdict(lambda: deque(maxlen=20))
        self._latencies: dict[str, deque[float]] = defaultdict(lambda: deque(maxlen=20))
        self._providers: dict[str, Provider] = {
            "gemini": GeminiProvider(),
            "openai_compat": OpenAICompatProvider(),
            "simulated": SimulatedProvider(),
        }

    def load_models(self) -> list[RegisteredModel]:
        if not self.models_path.exists():
            return []
        raw = json.loads(self.models_path.read_text(encoding="utf-8"))
        return [
            RegisteredModel(
                id=str(m["id"]),
                provider=str(m["provider"]),
                tier=str(m["tier"]),
                input_per_1m_usd=float(m["input_per_1m_usd"]),
                output_per_1m_usd=float(m["output_per_1m_usd"]),
                target_latency_ms=float(m["target_latency_ms"]),
                enabled=bool(m.get("enabled", True)),
            )
            for m in raw
        ]

    def get_error_rate(self, model_id: str) -> float:
        outcomes = self._outcomes[model_id]
        if not outcomes:
            return 0.0
        return sum(outcomes) / len(outcomes)

    def get_p95_latency(self, model_id: str) -> float:
        lats = self._latencies[model_id]
        if not lats:
            return 0.0
        return round(float(np.percentile(list(lats), 95)), 2)

    def _record_health(
        self,
        model_id: str,
        success: bool,
        latency_ms: float,
        db_path: Path | None = None,
    ) -> None:
        self._outcomes[model_id].append(0 if success else 1)
        if success and latency_ms > 0:
            self._latencies[model_id].append(latency_ms)

        outcomes = self._outcomes[model_id]
        total_calls = len(outcomes)
        error_count = sum(outcomes)
        error_rate = round(error_count / total_calls, 4) if total_calls else 0.0
        p95 = self.get_p95_latency(model_id)
        now = datetime.now(timezone.utc).isoformat()
        try:
            with db_session(db_path) as conn:
                conn.execute(
                    """
                    INSERT OR REPLACE INTO model_health (
                        model_id, total_calls, error_count, error_rate, p95_latency_ms, updated_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (model_id, total_calls, error_count, error_rate, p95, now),
                )
        except Exception:
            pass

    def select_candidates(self, tier: str) -> list[RegisteredModel]:
        models = [
            m
            for m in self.load_models()
            if m.tier == tier and m.enabled and self.get_error_rate(m.id) < 0.20
        ]
        models.sort(key=lambda m: m.total_price_score)
        return models

    def generate_with_failover(
        self,
        tier: str,
        prompt: str,
        system: str = "",
        temperature: float = 0.2,
        force_simulation: bool = False,
        db_path: Path | None = None,
    ) -> tuple[RawResult, str | None]:
        """Try cheapest healthy candidates in tier; failover on error, then simulate."""
        if force_simulation:
            sim = SimulatedProvider()
            return sim.generate(model=f"sim-{tier}", prompt=prompt, system=system), None

        candidates = self.select_candidates(tier)
        failover_from: str | None = None

        for idx, model in enumerate(candidates):
            provider = self._providers.get(model.provider)
            if provider is None:
                continue
            try:
                res = provider.generate(
                    model=model.id,
                    prompt=prompt,
                    system=system,
                    temperature=temperature,
                )
                self._record_health(
                    model.id, success=True, latency_ms=res.latency_ms, db_path=db_path
                )
                return res, failover_from
            except Exception:
                self._record_health(
                    model.id, success=False, latency_ms=0.0, db_path=db_path
                )
                if idx == 0:
                    failover_from = model.id

        sim = SimulatedProvider()
        return (
            sim.generate(model=f"sim-{tier}", prompt=prompt, system=system),
            failover_from,
        )


provider_registry = ProviderRegistry()
