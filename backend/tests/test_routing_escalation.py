"""Milestone 2 verification tests for estimator, RAG, AST sandbox, routing, and escalation."""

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
from estimator import estimate_complexity
from main import app
from rag import rag_retriever
from sandbox import evaluate_expression


def test_sandbox_safety_and_math() -> None:
    ok = evaluate_expression("15% of 2400 + sqrt(144)")
    assert ok["success"] is True
    assert ok["result"] == 372.0

    blocked = evaluate_expression("__import__('os').system('echo pwned')")
    assert blocked["success"] is False
    assert blocked["result"] is None


def test_rag_retrieval() -> None:
    chunks = rag_retriever.retrieve("What is the PTO annual leave carryover limit?", top_k=2)
    assert len(chunks) >= 1
    assert chunks[0].doc_id == "leave_policy.md"


def test_budget_preference_shifts_route() -> None:
    q = "Summarize our API rate limits and retry policy"
    strict_budget = estimate_complexity(q, budget_preference=0.0)
    max_accuracy = estimate_complexity(q, budget_preference=1.0)
    assert strict_budget["pathway"] == "fast"
    assert max_accuracy["complexity_score"] > strict_budget["complexity_score"]
    assert estimate_complexity("What is 2 + 2?", budget_preference=0.5)["pathway"] == "fast"


def test_four_routing_scenarios_via_api(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    test_db = tmp_path / "routing_test.db"
    monkeypatch.setattr(database, "settings", replace(settings, db_path=test_db))
    with TestClient(app) as client:
        # 1. Easy query -> fast path
        r1 = client.post(
            "/api/infer",
            json={"query": "What is the capital of France?", "budget_preference": 0.5},
        )
        assert r1.status_code == 200
        d1 = r1.json()
        assert d1["route"] == "fast"
        assert d1["escalated"] is False
        assert d1["baseline_comparison"]["cost_saved_pct"] > 80.0

        # 2. Policy/docs query -> moderate path with RAG citations
        r2 = client.post(
            "/api/infer",
            json={
                "query": "What is our company refund window and annual carryover policy?",
                "budget_preference": 0.5,
            },
        )
        assert r2.status_code == 200
        d2 = r2.json()
        assert d2["route"] == "moderate"
        assert len(d2["rag_sources"]) >= 1
        assert d2["escalated"] is False

        # 3. Complex calculation/risk query -> high_risk path with tool + verifier
        r3 = client.post(
            "/api/infer",
            json={
                "query": "Calculate 15% of 2400 and verify the financial compliance impact.",
                "budget_preference": 0.5,
            },
        )
        assert r3.status_code == 200
        d3 = r3.json()
        assert d3["route"] == "high_risk"
        assert len(d3["tool_outputs"]) >= 1
        assert d3["tool_outputs"][0]["result"] == 360.0
        assert d3["verifier_verdict"] is not None

        # 4. Ambiguous/hard query routed initially to fast -> triggers escalated: True
        r4 = client.post(
            "/api/infer",
            json={
                "query": "Maybe it is unclear whether this edge case should escalate?",
                "budget_preference": 0.0,
            },
        )
        assert r4.status_code == 200
        d4 = r4.json()
        assert d4["initial_route"] == "fast"
        assert d4["escalated"] is True
        assert d4["route"] in {"moderate", "high_risk"}
        assert any(step["node_type"] == "escalation" for step in d4["steps"])


def test_verifier_retry_fail_then_pass(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from llm_client import VerifierResult, llm_client

    test_db = tmp_path / "verifier_retry.db"
    monkeypatch.setattr(database, "settings", replace(settings, db_path=test_db))

    calls = iter(
        [
            VerifierResult(
                verdict="fail",
                score=0.42,
                issues="Missing intermediate step",
                prompt_tokens=30,
                completion_tokens=15,
                latency_ms=100.0,
                cost_usd=0.0001,
                model_id="gemini-2.5-flash",
                execution_mode="simulated",
            ),
            VerifierResult(
                verdict="pass",
                score=0.94,
                issues="All steps verified",
                prompt_tokens=30,
                completion_tokens=15,
                latency_ms=100.0,
                cost_usd=0.0001,
                model_id="gemini-2.5-flash",
                execution_mode="live",
            ),
        ]
    )
    monkeypatch.setattr(llm_client, "verify", lambda *a, **kw: next(calls))

    with TestClient(app) as client:
        resp = client.post(
            "/api/infer",
            json={
                "query": "Calculate 15% of 2400 and verify compliance.",
                "force_simulation": True,
            },
        )
    assert resp.status_code == 200
    body = resp.json()
    assert body["verified"] is True
    assert body["confidence"] == 0.94
    model_steps = [s for s in body["steps"] if s["node_type"] == "model"]
    assert len(model_steps) == 2
    assert any(s["status"] == "failed" for s in body["steps"])


def test_verifier_always_fail_returns_unverified(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from llm_client import VerifierResult, llm_client

    test_db = tmp_path / "verifier_fail.db"
    monkeypatch.setattr(database, "settings", replace(settings, db_path=test_db))

    fail_result = VerifierResult(
        verdict="fail",
        score=0.38,
        issues="Persistent audit failure",
        prompt_tokens=30,
        completion_tokens=15,
        latency_ms=100.0,
        cost_usd=0.0001,
        model_id="gemini-2.5-flash",
        execution_mode="live",
    )
    monkeypatch.setattr(llm_client, "verify", lambda *a, **kw: fail_result)

    with TestClient(app) as client:
        resp = client.post(
            "/api/infer",
            json={
                "query": "Calculate 15% of 2400 and verify compliance.",
                "force_simulation": True,
            },
        )
    assert resp.status_code == 200
    body = resp.json()
    assert body["verified"] is False
    assert body["confidence"] == 0.38
    assert body["verifier_verdict"].startswith("FAIL:")


def test_simulated_high_risk_is_not_marked_verified(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    test_db = tmp_path / "sim_not_verified.db"
    monkeypatch.setattr(database, "settings", replace(settings, db_path=test_db))

    with TestClient(app) as client:
        resp = client.post(
            "/api/infer",
            json={
                "query": "Calculate 15% of 2400 and verify the financial compliance impact.",
                "force_simulation": True,
            },
        )
    assert resp.status_code == 200
    body = resp.json()
    assert body["execution_mode"] == "simulated"
    assert body["verified"] is False
    assert "PASS" not in (body["verifier_verdict"] or "")


def test_realistic_phrasing_rag_and_math_translation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    test_db = tmp_path / "realistic_phrasing.db"
    monkeypatch.setattr(database, "settings", replace(settings, db_path=test_db))

    with TestClient(app) as client:
        r_refund = client.post(
            "/api/infer",
            json={"query": "What is our refund window?", "force_simulation": True},
        )
        assert r_refund.status_code == 200
        d_refund = r_refund.json()
        assert d_refund["route"] == "moderate"
        assert any(s["doc_id"] == "refund_rules.md" for s in d_refund["rag_sources"])

        r_mul = client.post(
            "/api/infer",
            json={"query": "What is 17 * 23?", "force_simulation": True},
        )
        assert r_mul.status_code == 200
        d_mul = r_mul.json()
        assert d_mul["route"] == "fast"
        assert d_mul["tool_outputs"][0]["result"] == 391
        assert d_mul["tool_outputs"][0]["source"] == "extracted"

        r_comp = client.post(
            "/api/infer",
            json={
                "query": "If I invest 5000 at 7% for 3 years compounded annually, what do I get?",
                "force_simulation": True,
            },
        )
        assert r_comp.status_code == 200
        d_comp = r_comp.json()
        assert d_comp["route"] == "high_risk"
        assert d_comp["tool_outputs"][0]["result"] == 6125.215
        assert d_comp["tool_outputs"][0]["source"] == "translated"

        r_roi = client.post(
            "/api/infer",
            json={
                "query": "Calculate the ROI if cost is 200 and revenue is 260",
                "force_simulation": True,
            },
        )
        assert r_roi.status_code == 200
        d_roi = r_roi.json()
        assert d_roi["route"] == "high_risk"
        assert d_roi["tool_outputs"][0]["result"] == 30.0
        assert d_roi["tool_outputs"][0]["source"] == "translated"


def test_self_consistency_hallucination_check_obscure_query(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    test_db = tmp_path / "hallucination_check.db"
    monkeypatch.setattr(database, "settings", replace(settings, db_path=test_db))

    with TestClient(app) as client:
        resp = client.post(
            "/api/infer",
            json={
                "query": "Who was the obscure 19th-century mayor of Zamunda?",
                "budget_preference": 0.5,
                "force_simulation": True,
                "hallucination_check": True,
            },
        )
    assert resp.status_code == 200
    body = resp.json()
    assert body["initial_route"] == "fast"
    assert body["escalated"] is True
    consistency_steps = [s for s in body["steps"] if s["node_type"] == "consistency"]
    assert len(consistency_steps) >= 1
    assert any(s["status"] == "escalated" for s in consistency_steps)
    assert any("DISAGREEMENT" in s["detail"] for s in consistency_steps)


def test_request_cost_and_latency_budget_caps_escalation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    test_db = tmp_path / "budget_cap.db"
    monkeypatch.setattr(database, "settings", replace(settings, db_path=test_db))

    with TestClient(app) as client:
        r_cost = client.post(
            "/api/infer",
            json={
                "query": "Maybe it is unclear whether this edge case should escalate?",
                "budget_preference": 0.0,
                "max_cost_usd": 0.00001,
                "force_simulation": True,
            },
        )
        assert r_cost.status_code == 200
        d_cost = r_cost.json()
        assert d_cost["route"] == "fast"
        assert d_cost["escalated"] is False
        assert d_cost["budget_capped"] is True
        assert any(
            s["node_type"] == "budget" and s["status"] == "capped"
            for s in d_cost["steps"]
        )

        r_lat = client.post(
            "/api/infer",
            json={
                "query": "Maybe another edge case is unclear?",
                "budget_preference": 0.0,
                "max_latency_ms": 150.0,
                "force_simulation": True,
            },
        )
        assert r_lat.status_code == 200
        d_lat = r_lat.json()
        assert d_lat["route"] == "fast"
        assert d_lat["budget_capped"] is True


def test_infer_stream_sse_events_order(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import json

    test_db = tmp_path / "stream_sse.db"
    monkeypatch.setattr(database, "settings", replace(settings, db_path=test_db))

    events: list[tuple[str, dict]] = []
    with TestClient(app) as client:
        with client.stream(
            "POST",
            "/api/infer/stream",
            json={"query": "What is the capital of France?", "force_simulation": True},
        ) as resp:
            assert resp.status_code == 200
            current_event = "message"
            for line in resp.iter_lines():
                if line.startswith("event:"):
                    current_event = line.split(":", 1)[1].strip()
                elif line.startswith("data:"):
                    payload = json.loads(line.split(":", 1)[1].strip())
                    events.append((current_event, payload))

    event_names = [e[0] for e in events]
    assert "step" in event_names
    assert "token" in event_names
    assert event_names[-1] == "result"
    first_step_idx = event_names.index("step")
    result_idx = event_names.index("result")
    assert first_step_idx < result_idx
    assert events[-1][1]["route"] == "fast"
