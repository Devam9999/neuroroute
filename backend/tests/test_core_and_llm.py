"""Milestone 1 verification tests for config, pricing, SQLite DB, LLM fallback, and /api/health."""

from __future__ import annotations

from pathlib import Path
import sys

from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from database import check_db_ready, init_db
from llm_client import LLMClient
from main import app
from pricing import calculate_cost_usd, fixed_heavy_baseline_cost_usd


def test_pricing_math() -> None:
    fast_cost = calculate_cost_usd("fast", 100, 50)
    heavy_cost = fixed_heavy_baseline_cost_usd()
    assert fast_cost > 0
    assert heavy_cost > fast_cost


def test_sqlite_init(tmp_path: Path) -> None:
    db_file = tmp_path / "test_neuroroute.db"
    init_db(db_file)
    assert check_db_ready(db_file) is True


def test_llm_simulation_fallback() -> None:
    client = LLMClient()
    res = client.generate(
        prompt="What is the capital of France?",
        tier="fast",
        force_simulation=True,
        simulate_delay=False,
    )
    assert res.execution_mode == "simulated"
    assert "Paris" in res.text
    assert 0.0 <= res.confidence <= 1.0
    assert res.cost_usd > 0


def test_health_endpoint() -> None:
    with TestClient(app) as client:
        resp = client.get("/api/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["mode"] in {"live", "simulated"}
    assert body["db_ready"] is True
    assert body["knowledge_docs_count"] == 5
    assert body["default_mode"] in {"live", "simulated"}


def test_self_consistency_disagreement_escalates_and_agreement_passes(
    tmp_path: Path, monkeypatch
) -> None:
    from dataclasses import replace
    from types import SimpleNamespace

    from config import settings
    import database
    import llm_client as llm_client_mod

    test_db = tmp_path / "self_consistency.db"
    monkeypatch.setattr(database, "settings", replace(settings, db_path=test_db))
    live_settings = replace(
        settings,
        gemini_api_key="test-key",
        force_simulation=False,
        confidence_method="self_consistency",
    )
    monkeypatch.setattr(llm_client_mod, "settings", live_settings)

    # 1. Disagreeing fast samples -> confidence < 0.75 -> triggers escalation
    disagree_samples = iter(["The answer is 42.", "The answer is 99."])

    class FakeModels:
        def generate_content(self, **_kwargs):
            txt = next(disagree_samples, "Consistent fallback answer.")
            return SimpleNamespace(
                text=txt,
                usage_metadata=SimpleNamespace(
                    prompt_token_count=20, candidates_token_count=10
                ),
            )

    monkeypatch.setattr(
        llm_client_mod.llm_client, "_client", SimpleNamespace(models=FakeModels())
    )

    with TestClient(app) as client:
        resp = client.post(
            "/api/infer",
            json={"query": "What is the capital of France?", "force_simulation": False},
        )
    assert resp.status_code == 200
    body = resp.json()
    assert body["initial_route"] == "fast"
    assert body["escalated"] is True

    # 2. Identical samples -> confidence >= 0.9
    class AgreeModels:
        def generate_content(self, **_kwargs):
            return SimpleNamespace(
                text="The capital of France is Paris.",
                usage_metadata=SimpleNamespace(
                    prompt_token_count=20, candidates_token_count=10
                ),
            )

    monkeypatch.setattr(
        llm_client_mod.llm_client, "_client", SimpleNamespace(models=AgreeModels())
    )
    res_agree = llm_client_mod.llm_client.generate(
        prompt="What is the capital of France?",
        tier="fast",
        force_simulation=False,
    )
    assert res_agree.confidence >= 0.9
    assert res_agree.confidence_method == "self_consistency"


def test_self_rating_parses_and_strips_line(monkeypatch) -> None:
    from dataclasses import replace
    from types import SimpleNamespace

    from config import settings
    import llm_client as llm_client_mod

    live_settings = replace(
        settings,
        gemini_api_key="test-key",
        force_simulation=False,
        confidence_method="self_rating",
    )
    monkeypatch.setattr(llm_client_mod, "settings", live_settings)

    class RatingModels:
        def generate_content(self, **_kwargs):
            return SimpleNamespace(
                text="Paris is the capital of France.\nCONFIDENCE: 0.92",
                usage_metadata=SimpleNamespace(
                    prompt_token_count=15, candidates_token_count=12
                ),
            )

    client = LLMClient()
    client._client = SimpleNamespace(models=RatingModels())
    res = client.generate(
        prompt="What is the capital of France?",
        tier="fast",
        force_simulation=False,
    )
    assert res.text == "Paris is the capital of France."
    assert res.confidence == 0.92
    assert res.confidence_method == "self_rating"


def test_health_reports_degraded_after_live_failure(
    tmp_path: Path, monkeypatch
) -> None:
    from dataclasses import replace
    from types import SimpleNamespace

    from config import settings
    import database
    import llm_client as llm_client_mod

    test_db = tmp_path / "degraded_health.db"
    monkeypatch.setattr(database, "settings", replace(settings, db_path=test_db))
    live_settings = replace(
        settings,
        gemini_api_key="test-key",
        force_simulation=False,
        confidence_method="heuristic",
    )
    monkeypatch.setattr(llm_client_mod, "settings", live_settings)
    monkeypatch.setattr(llm_client_mod, "last_live_error", None)
    monkeypatch.setattr(llm_client_mod, "last_live_success_at", None)
    monkeypatch.setattr(llm_client_mod, "live_calls", 0)
    monkeypatch.setattr(llm_client_mod, "live_failures", 0)

    class FailingModels:
        def generate_content(self, **_kwargs):
            raise RuntimeError("429 quota exceeded")

    monkeypatch.setattr(
        llm_client_mod.llm_client, "_client", SimpleNamespace(models=FailingModels())
    )

    with TestClient(app) as client:
        infer_resp = client.post(
            "/api/infer",
            json={"query": "What is the capital of France?", "force_simulation": False},
        )
        assert infer_resp.status_code == 200
        assert infer_resp.json()["execution_mode"] == "simulated"

        health_resp = client.get("/api/health")
        assert health_resp.status_code == 200
        health = health_resp.json()
        assert health["mode"] == "degraded"
        assert health["live_failures"] >= 1
        assert "RuntimeError" in health["last_live_error"]


def test_db_path_resolution_relative_and_absolute() -> None:
    from config import BASE_DIR, _resolve_db_path

    rel = _resolve_db_path("data/neuroroute.db")
    assert rel == BASE_DIR / "data/neuroroute.db"

    abs_posix = _resolve_db_path("/var/data/neuroroute.db")
    assert abs_posix == Path("/var/data/neuroroute.db")


def test_configurable_models_and_pricing_json(tmp_path: Path) -> None:
    import json
    from config import Settings
    from pricing import build_model_specs, load_pricing_table

    custom_pricing = tmp_path / "pricing.json"
    custom_pricing.write_text(
        json.dumps(
            {
                "models": [
                    {
                        "model_id": "custom-fast-model",
                        "input_per_1m_usd": 0.50,
                        "output_per_1m_usd": 1.50,
                        "target_latency_ms": 95.0,
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    table = load_pricing_table(custom_pricing)
    assert table["custom-fast-model"]["input_cost_per_1k"] == 0.0005

    custom_cfg = Settings(model_fast="custom-fast-model")
    specs = build_model_specs(cfg=custom_cfg, pricing_table=table)
    assert specs["fast"].model_id == "custom-fast-model"
    assert specs["fast"].input_cost_per_1k == 0.0005
    assert specs["fast"].target_latency_ms == 95.0

    # Default pricing.json loads cleanly
    default_table = load_pricing_table()
    assert "gemini-2.5-flash-lite" in default_table
    assert "gemini-2.5-pro" in default_table
