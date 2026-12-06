from dataclasses import replace
from pathlib import Path
import sys

from fastapi.testclient import TestClient
import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from config import settings  # noqa: E402
import database  # noqa: E402
from main import app  # noqa: E402

HEADERS = {"X-Forwarded-For": "10.43.0.1"}


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("FORCE_SIMULATION", "1")
    test_db = tmp_path / "test_baseline.db"
    monkeypatch.setattr(database, "settings", replace(settings, db_path=test_db))
    database.init_db()
    with TestClient(app) as test_client:
        reset_resp = test_client.post("/api/policy/reset", headers=HEADERS)
        assert reset_resp.status_code == 200
        yield test_client


def test_escalated_query_is_not_cheaper_than_heavyweight(client: TestClient) -> None:
    resp = client.post(
        "/api/infer",
        json={
            "query": "Maybe it is unclear whether this edge case should escalate?",
            "budget_preference": 0.0,
        },
        headers=HEADERS,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["route"] == "high_risk"
    assert data["escalated"] is True
    assert data["total_cost_usd"] >= data["baseline_comparison"]["fixed_heavy_cost_usd"]
    assert data["baseline_comparison"]["cost_saved_pct"] <= 0
    assert data["baseline_comparison"]["basis"] == "measured"


def test_direct_high_risk_query_matches_heavyweight_cost(client: TestClient) -> None:
    resp = client.post(
        "/api/infer",
        json={"query": "Calculate 15% of 2400 and verify the financial compliance impact."},
        headers=HEADERS,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert abs(data["baseline_comparison"]["cost_saved_pct"]) <= 0.5
    assert data["baseline_comparison"]["basis"] == "measured"


def test_fast_query_is_cheaper_and_estimated(client: TestClient) -> None:
    resp = client.post(
        "/api/infer",
        json={"query": "What is the capital of France?"},
        headers=HEADERS,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["total_cost_usd"] < data["baseline_comparison"]["fixed_heavy_cost_usd"]
    assert data["baseline_comparison"]["basis"] == "estimated"


def test_cache_hit_reuses_baseline_with_zero_cost(client: TestClient) -> None:
    first = client.post(
        "/api/infer",
        json={"query": "What is the capital of France?", "force_simulation": True},
        headers=HEADERS,
    )
    assert first.status_code == 200
    first_data = first.json()

    second = client.post(
        "/api/infer",
        json={"query": "What is the capital of France?", "force_simulation": True},
        headers=HEADERS,
    )
    assert second.status_code == 200
    second_data = second.json()

    assert second_data["cache_hit"] is True
    assert second_data["total_cost_usd"] == 0
    assert (
        second_data["baseline_comparison"]["fixed_heavy_cost_usd"]
        == first_data["baseline_comparison"]["fixed_heavy_cost_usd"]
    )


def test_router_no_longer_uses_max_fixed_heavy_padding() -> None:
    router_source = (BACKEND_DIR / "router.py").read_text(encoding="utf-8")
    assert "max(FIXED_HEAVY" not in router_source
