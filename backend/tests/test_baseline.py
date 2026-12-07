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


def test_live_estimated_baseline_uses_measured_heavy_traces(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import llm_client as llm_client_mod
    from schemas import (
        BaselineComparison,
        ComplexitySummary,
        InferResponse,
        StepTrace,
    )

    monkeypatch.delenv("FORCE_SIMULATION", raising=False)
    test_db = tmp_path / "test_live_baseline.db"
    monkeypatch.setattr(database, "settings", replace(settings, db_path=test_db))
    database.init_db()

    for idx, (c_ms, v_ms) in enumerate([(8500.0, 2500.0), (9000.0, 3000.0), (9500.0, 3500.0)]):
        trace = InferResponse(
            trace_id=f"live-heavy-{idx}",
            query=f"Complex query {idx}",
            execution_mode="live",
            answer="Verified complex answer.",
            route="high_risk",
            initial_route="high_risk",
            complexity=ComplexitySummary(
                complexity_score=0.85,
                risk_score=0.7,
                complexity_level="high",
                pathway="high_risk",
                allocated_budget="high",
                reasoning="Test",
            ),
            confidence=0.92,
            total_latency_ms=c_ms + v_ms,
            total_cost_usd=0.002,
            tokens_used=500,
            prompt_tokens=300,
            completion_tokens=200,
            steps=[
                StepTrace(
                    step_id="complex_reasoner",
                    name="Careful analysis",
                    node_type="model",
                    tier="high_risk",
                    status="completed",
                    latency_ms=c_ms,
                ),
                StepTrace(
                    step_id="verifier",
                    name="Second check",
                    node_type="verifier",
                    tier="verifier",
                    status="completed",
                    latency_ms=v_ms,
                ),
            ],
            baseline_comparison=BaselineComparison(
                fixed_heavy_latency_ms=c_ms + v_ms,
                fixed_heavy_cost_usd=0.002,
                latency_saved_ms=0.0,
                latency_saved_pct=0.0,
                cost_saved_usd=0.0,
                cost_saved_pct=0.0,
                basis="measured",
            ),
        )
        database.save_trace(trace)

    def _fake_generate(tier, prompt, system_instruction="", force_simulation=False, **_kwargs):
        return llm_client_mod.LLMResult(
            text="Paris is the capital of France.",
            confidence=0.92,
            prompt_tokens=20,
            completion_tokens=10,
            latency_ms=250.0,
            cost_usd=0.00001,
            model_id="gemini-3.5-flash-lite",
            execution_mode="live",
            confidence_method="self_reported",
        )

    monkeypatch.setattr(llm_client_mod.llm_client, "generate", _fake_generate)

    with TestClient(app) as test_client:
        resp = test_client.post(
            "/api/infer",
            json={"query": "What is the capital of France?"},
            headers={"X-Forwarded-For": "10.43.0.99"},
        )
    assert resp.status_code == 200
    data = resp.json()
    assert data["execution_mode"] == "live"
    assert data["route"] == "fast"
    assert data["baseline_comparison"]["basis"] == "estimated"
    assert data["baseline_comparison"]["baseline_sample_count"] == 3
    assert data["baseline_comparison"]["fixed_heavy_latency_ms"] == pytest.approx(12000.0)
