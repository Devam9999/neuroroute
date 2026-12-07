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
    assert body["total_queries"] == 21
    assert body["accuracy_pct"] == 100.0
    assert len(body["results"]) == 21
    assert all(item["passed"] for item in body["results"])
    assert body["neuroroute_avg_latency_ms"] < body["fixed_avg_latency_ms"]
    assert body["neuroroute_total_cost_usd"] < body["fixed_total_cost_usd"]
    assert body["latency_saved_pct"] > 0
    assert body["cost_saved_pct"] > 0
    assert body["escalation_rate"] > 0

    categories = {item["category"] for item in body["results"]}
    assert categories == {"easy", "rag", "high_risk", "escalation"}
    assert sum(body["route_breakdown"].values()) == 21


def test_query_cache_and_policy_learner(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    test_db = tmp_path / "policy_cache_test.db"
    monkeypatch.setattr(database, "settings", replace(settings, db_path=test_db))

    with TestClient(app) as client:
        # 1. Normalized query cache hit on repeat query with extra whitespace/casing
        r1 = client.post(
            "/api/infer",
            json={
                "query": "What is the capital of France?",
                "budget_preference": 0.5,
                "force_simulation": True,
            },
        )
        assert r1.status_code == 200
        assert r1.json()["cache_hit"] is False

        r2 = client.post(
            "/api/infer",
            json={
                "query": "  what   is the CAPITAL of france? ",
                "budget_preference": 0.5,
                "force_simulation": True,
            },
        )
        assert r2.status_code == 200
        d2 = r2.json()
        assert d2["cache_hit"] is True
        assert d2["total_cost_usd"] == 0.0
        assert d2["tokens_used"] == 0

        # 2. Policy learner adapts after 5 ambiguous escalations (min window size 5, EMA > 0.25)
        for idx in range(5):
            esc = client.post(
                "/api/infer",
                json={
                    "query": f"Maybe this edge case {idx} is unclear and ambiguous?",
                    "budget_preference": 0.0,
                    "force_simulation": True,
                },
            )
            assert esc.status_code == 200
            assert esc.json()["escalated"] is True

        # 6th ambiguous query should now promote directly without wasting an escalation hop
        promoted = client.post(
            "/api/infer",
            json={
                "query": "Maybe this 4th edge case is also unclear?",
                "budget_preference": 0.0,
                "force_simulation": True,
            },
        )
        assert promoted.status_code == 200
        pd = promoted.json()
        assert pd["route"] == "high_risk"
        assert pd["escalated"] is False
        assert pd["promoted_by_policy"] is True

        tel = client.get("/api/telemetry").json()
        assert tel["cache_hits"] == 1
        amb_policy = next(
            p for p in tel["learned_policies"] if p["category"] == "ambiguous"
        )
        assert amb_policy["dynamic_threshold"] < 0.75

        # 3. Reset policy restores 0.75 threshold
        reset_resp = client.post("/api/policy/reset")
        assert reset_resp.status_code == 200
        reset_amb = next(
            p for p in reset_resp.json()["policies"] if p["category"] == "ambiguous"
        )
        assert reset_amb["dynamic_threshold"] == 0.75
        assert reset_amb["total_runs"] == 0


def test_benchmark_stable_after_policy_drift(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    test_db = tmp_path / "policy_drift_benchmark.db"
    monkeypatch.setattr(database, "settings", replace(settings, db_path=test_db))

    with TestClient(app) as client:
        for i in range(8):
            resp = client.post(
                "/api/infer",
                json={
                    "query": f"maybe unclear thing {i}",
                    "budget_preference": 0.0,
                    "force_simulation": True,
                },
            )
            assert resp.status_code == 200

        tel = client.get("/api/telemetry").json()
        amb_policy = next(
            p for p in tel["learned_policies"] if p["category"] == "ambiguous"
        )
        assert amb_policy["dynamic_threshold"] < 0.75

        bench = client.post("/api/benchmark", json={"force_simulation": True})
        assert bench.status_code == 200
        assert bench.json()["accuracy_pct"] == 100.0


def test_two_way_windowed_policy_adaptation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from policy import get_category_policy, record_policy_outcome

    test_db = tmp_path / "two_way_policy.db"
    monkeypatch.setattr(database, "settings", replace(settings, db_path=test_db))
    database.init_db(test_db)

    # 10 escalations -> threshold drops
    for _ in range(10):
        record_policy_outcome("ambiguous", escalated=True, db_path=test_db)
    low_thresh = get_category_policy("ambiguous", db_path=test_db).dynamic_threshold
    assert 0.45 <= low_thresh < 0.75

    # 20 non-escalations -> threshold rises back toward default
    for _ in range(20):
        record_policy_outcome("ambiguous", escalated=False, db_path=test_db)
    recovered = get_category_policy("ambiguous", db_path=test_db).dynamic_threshold
    assert low_thresh < recovered <= 0.85

    with TestClient(app) as client:
        hist_resp = client.get("/api/policy/history?category=ambiguous")
        assert hist_resp.status_code == 200
        history = hist_resp.json()["history"]
        assert len(history) >= 2
        assert any(h["reason"].startswith("ema_high:") for h in history)
        assert any(h["reason"].startswith("ema_low:") for h in history)


def test_cache_skips_fallback_and_respects_ttl(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    test_db = tmp_path / "cache_correctness.db"
    monkeypatch.setattr(database, "settings", replace(settings, db_path=test_db))

    with TestClient(app) as client:
        # 1. Live fallback (force_simulation=False, no API key -> execution_mode=simulated) must NOT be cached
        r1 = client.post(
            "/api/infer",
            json={"query": "What is the capital of France?", "force_simulation": False},
        )
        assert r1.status_code == 200
        assert r1.json()["execution_mode"] == "simulated"
        assert r1.json()["cache_hit"] is False

        r2 = client.post(
            "/api/infer",
            json={"query": "What is the capital of France?", "force_simulation": False},
        )
        assert r2.status_code == 200
        assert r2.json()["cache_hit"] is False

        # 2. Explicit force_simulation=True caches, and expired TTL is treated as miss
        c1 = client.post(
            "/api/infer",
            json={"query": "What is the capital of France?", "force_simulation": True},
        )
        assert c1.status_code == 200
        assert c1.json()["cache_hit"] is False

        with database.db_session(test_db) as conn:
            conn.execute(
                "UPDATE query_cache SET expires_at = '2000-01-01T00:00:00+00:00'"
            )

        c2 = client.post(
            "/api/infer",
            json={"query": "What is the capital of France?", "force_simulation": True},
        )
        assert c2.status_code == 200
        assert c2.json()["cache_hit"] is False

        # 3. DELETE /api/cache clears remaining entries
        del_resp = client.delete("/api/cache")
        assert del_resp.status_code == 200
        assert del_resp.json()["cleared"] >= 1


def test_semantic_cache_hit_and_numeric_guard(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    test_db = tmp_path / "semantic_cache.db"
    monkeypatch.setattr(database, "settings", replace(settings, db_path=test_db))

    with TestClient(app) as client:
        r1 = client.post(
            "/api/infer",
            json={"query": "What is our refund window?", "force_simulation": True},
        )
        assert r1.status_code == 200
        assert r1.json()["cache_hit"] is False

        r2 = client.post(
            "/api/infer",
            json={
                "query": "what's the refund window for us",
                "force_simulation": True,
            },
        )
        assert r2.status_code == 200
        d2 = r2.json()
        assert d2["cache_hit"] is True
        assert d2["cache_type"] == "semantic"
        assert d2["cache_similarity"] >= 0.92
        assert d2["cached_query"] == "What is our refund window?"

        # Different numbers / math_logic must NEVER hit semantic cache
        m1 = client.post(
            "/api/infer",
            json={"query": "15% of 2400", "force_simulation": True},
        )
        assert m1.status_code == 200
        assert m1.json()["cache_hit"] is False

        m2 = client.post(
            "/api/infer",
            json={"query": "16% of 2400", "force_simulation": True},
        )
        assert m2.status_code == 200
        assert m2.json()["cache_hit"] is False


def test_measured_ab_benchmark(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import main as main_mod

    test_db = tmp_path / "measured_benchmark.db"
    monkeypatch.setattr(database, "settings", replace(settings, db_path=test_db))
    main_mod.limiter._storage.reset()

    try:
        with TestClient(app) as client:
            resp = client.post(
                "/api/benchmark",
                json={"force_simulation": True, "mode": "measured"},
            )
        assert resp.status_code == 200
        body = resp.json()
        assert body["measured"] is True
        assert body["accuracy_pct"] == 100.0
        assert body["answer_agreement_pct"] is not None
        assert body["answer_agreement_pct"] > 0
        assert all(item["heavy_answer"] for item in body["results"])
    finally:
        main_mod.limiter._storage.reset()


def test_feedback_lowers_threshold_and_updates_accuracy(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    test_db = tmp_path / "feedback_test.db"
    monkeypatch.setattr(database, "settings", replace(settings, db_path=test_db))

    with TestClient(app) as client:
        r1 = client.post(
            "/api/infer",
            json={"query": "What is the capital of France?", "force_simulation": True},
        )
        assert r1.status_code == 200
        d1 = r1.json()
        assert d1["route"] == "fast"

        fb = client.post(
            "/api/feedback",
            json={
                "trace_id": d1["trace_id"],
                "correct": False,
                "note": "Missed nuance",
            },
        )
        assert fb.status_code == 200
        fb_body = fb.json()
        assert fb_body["category"] == "simple"
        assert fb_body["new_threshold"] < 0.75
        assert fb_body["user_accuracy"] == 0.0

        tel = client.get("/api/telemetry").json()
        simple_pol = next(
            p for p in tel["learned_policies"] if p["category"] == "simple"
        )
        assert simple_pol["dynamic_threshold"] == fb_body["new_threshold"]
        assert simple_pol["user_accuracy"] == 0.0
        assert simple_pol["rated_count"] == 1

        hist = client.get("/api/policy/history?category=simple").json()["history"]
        assert any(h["reason"] == "feedback" for h in hist)


def test_multi_turn_session_memory_resolves_context(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    test_db = tmp_path / "session_memory.db"
    monkeypatch.setattr(database, "settings", replace(settings, db_path=test_db))

    with TestClient(app) as client:
        sid = "session-order-test-1"
        t1 = client.post(
            "/api/infer",
            json={
                "query": "My order total is 500",
                "session_id": sid,
                "force_simulation": True,
            },
        )
        assert t1.status_code == 200

        t2 = client.post(
            "/api/infer",
            json={
                "query": "What is 15% of that?",
                "session_id": sid,
                "force_simulation": True,
            },
        )
        assert t2.status_code == 200
        d2 = t2.json()
        assert "75" in d2["answer"]
        assert any(t["result"] == 75.0 for t in d2["tool_outputs"])


def test_structured_output_validates_against_schema(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import json
    import jsonschema

    test_db = tmp_path / "structured_ok.db"
    monkeypatch.setattr(database, "settings", replace(settings, db_path=test_db))

    schema = {
        "type": "object",
        "required": ["summary", "count", "tags"],
        "properties": {
            "summary": {"type": "string"},
            "count": {"type": "integer"},
            "tags": {"type": "array", "items": {"type": "string"}},
        },
    }

    with TestClient(app) as client:
        resp = client.post(
            "/api/infer",
            json={
                "query": "Summarize the capital of France",
                "force_simulation": True,
                "response_schema": schema,
            },
        )
        assert resp.status_code == 200
        body = resp.json()
        parsed = json.loads(body["answer"])
        jsonschema.validate(instance=parsed, schema=schema)
        assert any(
            s["node_type"] == "schema" and s["status"] == "completed"
            for s in body["steps"]
        )


def test_structured_output_escalates_on_validation_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import json
    import jsonschema
    import router as router_mod

    test_db = tmp_path / "structured_escalate.db"
    monkeypatch.setattr(database, "settings", replace(settings, db_path=test_db))

    schema = {
        "type": "object",
        "required": ["city", "population_millions"],
        "properties": {
            "city": {"type": "string"},
            "population_millions": {"type": "number"},
        },
    }

    real_generate = router_mod.llm_client.generate

    def flaky_generate(*args, **kwargs):
        tier = kwargs.get("tier")
        res = real_generate(*args, **kwargs)
        if tier == "fast":
            res = replace(res, text="{not valid json")
        return res

    monkeypatch.setattr(router_mod.llm_client, "generate", flaky_generate)

    with TestClient(app) as client:
        resp = client.post(
            "/api/infer",
            json={
                "query": "What is the capital of France?",
                "force_simulation": True,
                "response_schema": schema,
            },
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["escalated"] is True
        assert body["route"] == "high_risk"
        parsed = json.loads(body["answer"])
        jsonschema.validate(instance=parsed, schema=schema)
        schema_steps = [s for s in body["steps"] if s["node_type"] == "schema"]
        assert len(schema_steps) == 2
        assert schema_steps[0]["status"] == "escalated"
        assert schema_steps[1]["status"] == "completed"


def test_rag_doc_upload_reloads_index_and_retrieves(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from rag import rag_retriever

    test_db = tmp_path / "rag_upload.db"
    monkeypatch.setattr(database, "settings", replace(settings, db_path=test_db))

    uploaded_path = rag_retriever.docs_dir / "temp_zephyr_policy.md"
    try:
        with TestClient(app) as client:
            md_content = (
                "# Zephyr Protocol\n"
                "Our Zephyr quantum widget warranty is 999 days with instant replacement.\n"
            )
            up_resp = client.post(
                "/api/docs/upload",
                files={
                    "file": (
                        "../temp_zephyr_policy.md",
                        md_content.encode("utf-8"),
                        "text/markdown",
                    )
                },
            )
            assert up_resp.status_code == 200
            up_body = up_resp.json()
            assert up_body["doc"]["filename"] == "temp_zephyr_policy.md"
            assert up_body["doc"]["chunk_count"] >= 1

            docs_resp = client.get("/api/docs")
            assert docs_resp.status_code == 200
            filenames = [d["filename"] for d in docs_resp.json()["docs"]]
            assert "temp_zephyr_policy.md" in filenames

            infer_resp = client.post(
                "/api/infer",
                json={
                    "query": "What is our Zephyr quantum widget warranty?",
                    "force_simulation": True,
                },
            )
            assert infer_resp.status_code == 200
            inf = infer_resp.json()
            assert any(
                s["doc_id"] == "temp_zephyr_policy.md" for s in inf["rag_sources"]
            )
            assert "999 days" in inf["answer"]
    finally:
        if uploaded_path.exists():
            uploaded_path.unlink()
        rag_retriever.reload()


def test_trace_lookup_by_id_and_404(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    test_db = tmp_path / "trace_lookup.db"
    monkeypatch.setattr(database, "settings", replace(settings, db_path=test_db))

    with TestClient(app) as client:
        inf_resp = client.post(
            "/api/infer",
            json={"query": "What is 2 + 2?", "force_simulation": True},
        )
        assert inf_resp.status_code == 200
        created = inf_resp.json()

        get_resp = client.get(f"/api/traces/{created['trace_id']}")
        assert get_resp.status_code == 200
        fetched = get_resp.json()
        assert fetched["trace_id"] == created["trace_id"]
        assert fetched["query"] == created["query"]
        assert fetched["answer"] == created["answer"]
        assert fetched["route"] == created["route"]
        assert len(fetched["steps"]) == len(created["steps"])

        missing_resp = client.get("/api/traces/nonexistent-trace-id-999")
        assert missing_resp.status_code == 404


def test_active_threshold_reflects_learned_policy(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    test_db = tmp_path / "active_threshold.db"
    monkeypatch.setattr(database, "settings", replace(settings, db_path=test_db))

    with TestClient(app) as client:
        for idx in range(6):
            r = client.post(
                "/api/infer",
                json={
                    "query": f"Maybe this edge case #{idx} is unclear and ambiguous?",
                    "budget_preference": 0.0,
                    "force_simulation": True,
                },
            )
            assert r.status_code == 200

        follow = client.post(
            "/api/infer",
            json={
                "query": "Maybe this final edge case is unclear?",
                "budget_preference": 0.0,
                "force_simulation": True,
            },
        )
        assert follow.status_code == 200
        body = follow.json()
        assert body["policy_category"] == "ambiguous"
        assert body["active_threshold"] < 0.75


def test_rag_min_cite_score_filters_weak_citations(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    test_db = tmp_path / "rag_cite_filter.db"
    monkeypatch.setattr(database, "settings", replace(settings, db_path=test_db))

    with TestClient(app) as client:
        # Ambiguous query may match a weak snippet (< 0.25) -> must be excluded
        amb = client.post(
            "/api/infer",
            json={
                "query": "Maybe it is unclear whether this edge case should escalate?",
                "budget_preference": 0.0,
                "force_simulation": True,
            },
        )
        assert amb.status_code == 200
        for src in amb.json()["rag_sources"]:
            assert src["score"] >= 0.25

        # Strong policy query -> leave_policy.md (>= 0.25) must be included
        leave = client.post(
            "/api/infer",
            json={
                "query": "What is the PTO annual leave carryover limit?",
                "force_simulation": True,
            },
        )
        assert leave.status_code == 200
        leave_sources = leave.json()["rag_sources"]
        assert any(s["doc_id"] == "leave_policy.md" for s in leave_sources)
        assert all(s["score"] >= 0.25 for s in leave_sources)


def test_latest_benchmark_persists_in_telemetry_and_survives_policy_reset(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("FORCE_SIMULATION", "1")
    test_db = tmp_path / "test_telemetry_benchmark_latest.db"
    monkeypatch.setattr(database, "settings", replace(settings, db_path=test_db))
    database.init_db()
    headers = {"X-Forwarded-For": "10.45.0.1"}

    with TestClient(app) as client:
        initial = client.get("/api/telemetry", headers=headers)
        assert initial.status_code == 200
        initial_data = initial.json()
        assert initial_data["latest_benchmark"] is None
        assert initial_data["benchmark_size"] > 0
        assert (
            sum(initial_data["benchmark_categories"].values())
            == initial_data["benchmark_size"]
        )

        bench = client.post(
            "/api/benchmark", json={"force_simulation": True}, headers=headers
        )
        assert bench.status_code == 200
        bench_data = bench.json()

        after_bench = client.get("/api/telemetry", headers=headers)
        assert after_bench.status_code == 200
        latest = after_bench.json()["latest_benchmark"]
        assert latest is not None
        assert latest["total_queries"] == bench_data["total_queries"]
        assert latest["accuracy_pct"] == 100.0
        assert latest["run_at"] == bench_data["created_at"]
        assert latest["cost_saved_pct"] == bench_data["cost_saved_pct"]

        reset_resp = client.post("/api/policy/reset", headers=headers)
        assert reset_resp.status_code == 200

        after_reset = client.get("/api/telemetry", headers=headers)
        assert after_reset.status_code == 200
        assert after_reset.json()["latest_benchmark"] is not None
        assert (
            after_reset.json()["latest_benchmark"]["total_queries"]
            == bench_data["total_queries"]
        )
