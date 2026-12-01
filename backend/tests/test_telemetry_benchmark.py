"""Milestone 3 verification tests for SQLite trace persistence, /api/telemetry, and /api/benchmark."""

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
from main import app


def test_telemetry_empty_and_after_infer(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    test_db = tmp_path / "telemetry_test.db"
    monkeypatch.setattr(database, "settings", replace(settings, db_path=test_db))

    with TestClient(app) as client:
        empty_resp = client.get("/api/telemetry")
        assert empty_resp.status_code == 200
        empty_body = empty_resp.json()
        assert empty_body["total_requests"] == 0
        assert empty_body["recent_traces"] == []
        assert empty_body["route_breakdown"] == {
            "fast": 0,
            "moderate": 0,
            "high_risk": 0,
        }

        # Run 2 inference calls (1 fast, 1 escalation)
        r1 = client.post(
            "/api/infer",
            json={
                "query": "What is the capital of France?",
                "budget_preference": 0.5,
                "force_simulation": True,
            },
        )
        assert r1.status_code == 200

        r2 = client.post(
            "/api/infer",
            json={
                "query": "Maybe it is unclear whether this edge case should escalate?",
                "budget_preference": 0.0,
                "force_simulation": True,
            },
        )
        assert r2.status_code == 200

        tel_resp = client.get("/api/telemetry")
        assert tel_resp.status_code == 200
        tel = tel_resp.json()

        assert tel["total_requests"] == 2
        assert tel["avg_latency_ms"] > 0
        assert tel["total_cost_usd"] > 0
        assert tel["baseline_cost_usd"] > tel["total_cost_usd"]
        assert tel["cost_saved_pct"] > 0
        assert tel["latency_saved_pct"] > 0
        assert tel["escalation_rate"] == 50.0
        assert sum(tel["route_breakdown"].values()) == 2
        assert len(tel["recent_traces"]) == 2
        # Most recent trace should be first
        assert tel["recent_traces"][0]["id"] == r2.json()["trace_id"]
        assert len(tel["recent_traces"][0]["steps"]) >= 3
        assert "fixed_heavy_cost_usd" in tel["recent_traces"][0]["baseline_comparison"]


def test_benchmark_endpoint(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    test_db = tmp_path / "benchmark_test.db"
    monkeypatch.setattr(database, "settings", replace(settings, db_path=test_db))

    with TestClient(app) as client:
        resp = client.post("/api/benchmark", json={"force_simulation": True})

    assert resp.status_code == 200
    body = resp.json()
    assert body["total_queries"] == 15
    assert len(body["results"]) == 15
    assert body["neuroroute_avg_latency_ms"] < body["fixed_avg_latency_ms"]
    assert body["neuroroute_total_cost_usd"] < body["fixed_total_cost_usd"]
    assert body["latency_saved_pct"] > 0
    assert body["cost_saved_pct"] > 0
    assert body["escalation_rate"] > 0

    categories = {item["category"] for item in body["results"]}
    assert categories == {"easy", "rag", "high_risk", "escalation"}
    assert sum(body["route_breakdown"].values()) == 15
