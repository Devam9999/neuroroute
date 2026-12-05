"""Feature F6 verification tests for multi-provider registry, health tracking, and failover."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path
import sys

from fastapi.testclient import TestClient
import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from config import settings
import database
import llm_client as llm_client_mod
from main import app
from providers.base import RawResult
from providers.registry import ProviderRegistry


def test_provider_registry_failover_and_health_tracking(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    test_db = tmp_path / "provider_health.db"
    monkeypatch.setattr(database, "settings", replace(settings, db_path=test_db))
    database.init_db(test_db)

    registry = ProviderRegistry()

    class FailingGemini:
        def generate(self, model: str, prompt: str, system: str = "", temperature: float = 0.2) -> RawResult:
            raise RuntimeError("Upstream 503 unavailable")

    class HealthyOpenAI:
        def generate(self, model: str, prompt: str, system: str = "", temperature: float = 0.2) -> RawResult:
            return RawResult(
                text="Paris is the capital of France.",
                prompt_tokens=20,
                completion_tokens=10,
                latency_ms=85.0,
                model_id=model,
                provider="openai_compat",
                execution_mode="live",
            )

    registry._providers["gemini"] = FailingGemini()
    registry._providers["openai_compat"] = HealthyOpenAI()

    raw, failover_from = registry.generate_with_failover(
        tier="fast",
        prompt="What is the capital of France?",
        db_path=test_db,
    )
    assert raw.provider == "openai_compat"
    assert raw.model_id == "llama3.2:3b"
    assert failover_from == "gemini-2.5-flash-lite"
    assert registry.get_error_rate("gemini-2.5-flash-lite") == 1.0
    assert registry.get_p95_latency("llama3.2:3b") == 85.0

    # Verify persisted in SQLite model_health
    with database.db_session(test_db) as conn:
        rows = {
            r["model_id"]: dict(r)
            for r in conn.execute("SELECT * FROM model_health").fetchall()
        }
    assert rows["gemini-2.5-flash-lite"]["error_count"] == 1
    assert rows["llama3.2:3b"]["p95_latency_ms"] == 85.0


def test_infer_step_detail_records_failover_from(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    test_db = tmp_path / "infer_failover.db"
    monkeypatch.setattr(database, "settings", replace(settings, db_path=test_db))
    monkeypatch.setattr(
        llm_client_mod,
        "settings",
        replace(
            settings,
            gemini_api_key="test-key",
            force_simulation=False,
            confidence_method="heuristic",
        ),
    )

    class FailingClient:
        class models:
            @staticmethod
            def generate_content(**_kwargs):
                raise RuntimeError("Simulated Gemini failure")

    monkeypatch.setattr(llm_client_mod.llm_client, "_client", FailingClient())

    import providers.registry as reg_mod

    monkeypatch.setattr(reg_mod.provider_registry, "_outcomes", reg_mod.defaultdict(lambda: reg_mod.deque(maxlen=20)))
    monkeypatch.setattr(reg_mod.provider_registry, "_latencies", reg_mod.defaultdict(lambda: reg_mod.deque(maxlen=20)))

    class HealthyFallback:
        def generate(self, model: str, prompt: str, system: str = "", temperature: float = 0.2) -> RawResult:
            return RawResult(
                text="The capital of France is Paris.",
                prompt_tokens=20,
                completion_tokens=10,
                latency_ms=90.0,
                model_id=model,
                provider="openai_compat",
                execution_mode="live",
            )

    monkeypatch.setitem(reg_mod.provider_registry._providers, "openai_compat", HealthyFallback())

    with TestClient(app) as client:
        resp = client.post(
            "/api/infer",
            json={"query": "What is the capital of France?", "force_simulation": False},
        )
    assert resp.status_code == 200
    body = resp.json()
    model_steps = [s for s in body["steps"] if s["node_type"] == "model"]
    assert any("failover_from=" in s["detail"] for s in model_steps)
