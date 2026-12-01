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
