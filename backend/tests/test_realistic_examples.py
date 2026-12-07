from dataclasses import replace
from pathlib import Path
import re
import sys

from fastapi.testclient import TestClient
import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_DIR.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from benchmark import BENCHMARK_SUITE  # noqa: E402
from config import settings  # noqa: E402
import database  # noqa: E402
from estimator import estimate_complexity  # noqa: E402
from main import app  # noqa: E402

HEADERS = {"X-Forwarded-For": "10.48.0.1"}


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("FORCE_SIMULATION", "1")
    test_db = tmp_path / "test_realistic_examples.db"
    monkeypatch.setattr(database, "settings", replace(settings, db_path=test_db))
    database.init_db()
    with TestClient(app) as test_client:
        reset_resp = test_client.post("/api/policy/reset", headers=HEADERS)
        assert reset_resp.status_code == 200
        yield test_client


def test_refund_conflicting_conditions_escalates(client: TestClient) -> None:
    resp = client.post(
        "/api/infer",
        json={
            "query": "Can I get a refund if I cancelled after the deadline but the product was faulty?",
            "budget_preference": 0.5,
        },
        headers=HEADERS,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["escalated"] is True
    assert data["route"] == "high_risk"
    assert data["policy_category"] == "ambiguous"
    assert data["answer"].startswith("Your question has two conditions")
    assert 'On "Can I get a refund if I cancelled after the deadline"' in data["answer"]
    assert 'On "the product was faulty"' in data["answer"]
    assert "refund_rules.md" in data["answer"]
    on_lines = [line for line in data["answer"].splitlines() if line.startswith("On ")]
    assert len(on_lines) == 2
    assert on_lines[0].split(":", 1)[1].strip() != on_lines[1].split(":", 1)[1].strip()
    assert any("passed up" in line for line in data["story"])


def test_rollback_conflicting_conditions_escalates(client: TestClient) -> None:
    resp = client.post(
        "/api/infer",
        json={
            "query": "Should we roll back the deployment if error rates are rising but the canary looks healthy?",
            "budget_preference": 0.5,
        },
        headers=HEADERS,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["escalated"] is True
    assert data["route"] == "high_risk"
    assert data["answer"].startswith("Your question has two conditions")
    assert "deployment_checklist.md" in data["answer"]
    assert "Canary Rollout" in data["answer"]


def test_compound_growth_money_translation(client: TestClient) -> None:
    resp = client.post(
        "/api/infer",
        json={
            "query": "If I invest ₹10,000 at 8% a year for 5 years, how much will I have?",
            "budget_preference": 0.5,
        },
        headers=HEADERS,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["route"] == "high_risk"
    assert data["rag_sources"] == []
    assert "Leave" not in data["answer"] and "leave_policy" not in data["answer"]
    translated = [t for t in data["tool_outputs"] if t.get("source") == "translated"]
    assert len(translated) >= 1
    assert abs(float(translated[0]["result"]) - 14693.28) < 0.01
    assert "₹14,693.28" in data["answer"]
    assert "14693.280768" in data["answer"]
    assert all(not line.startswith("Looked up:") for line in data["story"])


def test_gst_percentage_money_translation(client: TestClient) -> None:
    resp = client.post(
        "/api/infer",
        json={
            "query": "What is 18% GST on ₹2,500?",
            "budget_preference": 0.5,
        },
        headers=HEADERS,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["rag_sources"] == []
    assert "₹450.00" in data["answer"]


def test_simple_fact_capital_of_france(client: TestClient) -> None:
    resp = client.post(
        "/api/infer",
        json={
            "query": "What is the capital of France?",
            "budget_preference": 0.5,
        },
        headers=HEADERS,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["route"] == "fast"
    assert "Paris" in data["answer"]
    assert data["escalated"] is False


def test_leave_carryover_rag_route(client: TestClient) -> None:
    resp = client.post(
        "/api/infer",
        json={
            "query": "How many unused leave days can I carry over to next year?",
            "budget_preference": 0.5,
        },
        headers=HEADERS,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["route"] == "moderate"
    assert any(
        s["doc_id"] == "leave_policy.md" and s["score"] >= 0.25
        for s in data["rag_sources"]
    )
    assert "5" in data["answer"]


def test_contrast_without_condition_is_not_conflicting() -> None:
    est = estimate_complexity("What is the capital of France but in winter?")
    assert "conflicting_conditions" not in est["signals"]


def test_benchmark_passes_with_21_queries(client: TestClient) -> None:
    resp = client.post(
        "/api/benchmark",
        json={"force_simulation": True},
        headers=HEADERS,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["accuracy_pct"] == 100.0
    assert data["total_queries"] == 21


def test_no_staged_forbidden_words_in_presets_or_benchmark() -> None:
    forbidden = ("escalate", "edge case", "ambiguous", "unclear", "maybe")
    for case in BENCHMARK_SUITE:
        lower = case.query.lower()
        for word in forbidden:
            assert word not in lower, f"Forbidden word '{word}' in benchmark: {case.query}"

    explain_ts = (REPO_ROOT / "frontend" / "src" / "content" / "explain.ts").read_text(
        encoding="utf-8"
    )
    presets_block = explain_ts.split("export const PRESETS", 1)[1]
    for word in forbidden:
        assert not re.search(rf"\b{re.escape(word)}\b", presets_block, re.IGNORECASE), (
            f"Forbidden word '{word}' in explain.ts PRESETS"
        )


def test_route_path_and_cache_hit_and_no_biggest_ai_in_story(
    client: TestClient,
) -> None:
    fast_resp = client.post(
        "/api/infer",
        json={
            "query": "What is the capital of France?",
            "budget_preference": 0.5,
            "force_simulation": True,
        },
        headers=HEADERS,
    )
    assert fast_resp.status_code == 200
    assert fast_resp.json()["route_path"] == ["fast"]

    cached_resp = client.post(
        "/api/infer",
        json={
            "query": "What is the capital of France?",
            "budget_preference": 0.5,
            "force_simulation": True,
        },
        headers=HEADERS,
    )
    assert cached_resp.status_code == 200
    cached_data = cached_resp.json()
    assert cached_data["cache_hit"] is True
    assert cached_data["route_path"] == ["fast"]

    refund_resp = client.post(
        "/api/infer",
        json={
            "query": "Can I get a refund if I cancelled after the deadline but the product was faulty?",
            "budget_preference": 0.5,
        },
        headers=HEADERS,
    )
    assert refund_resp.status_code == 200
    assert refund_resp.json()["route_path"] == ["moderate", "high_risk"]

    story_src = (BACKEND_DIR / "story.py").read_text(encoding="utf-8")
    assert "biggest ai" not in story_src.lower()


def test_cache_version_bump_causes_miss_and_startup_cleanup(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import router as router_mod

    test_db = tmp_path / "test_cache_version.db"
    monkeypatch.setattr(database, "settings", replace(settings, db_path=test_db))
    database.init_db()

    with TestClient(app) as client:
        r1 = client.post(
            "/api/infer",
            json={
                "query": "What is the capital of France?",
                "budget_preference": 0.5,
                "force_simulation": True,
            },
            headers=HEADERS,
        )
        assert r1.status_code == 200
        assert r1.json()["cache_hit"] is False

        r2 = client.post(
            "/api/infer",
            json={
                "query": "What is the capital of France?",
                "budget_preference": 0.5,
                "force_simulation": True,
            },
            headers=HEADERS,
        )
        assert r2.status_code == 200
        assert r2.json()["cache_hit"] is True

        bumped = replace(settings, db_path=test_db, cache_version="2026-12-07-999")
        monkeypatch.setattr(router_mod, "settings", bumped)
        monkeypatch.setattr(database, "settings", bumped)

        r3 = client.post(
            "/api/infer",
            json={
                "query": "What is the capital of France?",
                "budget_preference": 0.5,
                "force_simulation": True,
            },
            headers=HEADERS,
        )
        assert r3.status_code == 200
        assert r3.json()["cache_hit"] is False

        database.init_db()
        with database.db_session() as conn:
            stale = conn.execute(
                "SELECT COUNT(*) FROM query_cache WHERE cache_key NOT LIKE ?",
                ("2026-12-07-999|%",),
            ).fetchone()[0]
        assert stale == 0
