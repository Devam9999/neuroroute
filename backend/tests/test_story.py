"""Tests for truthful backend execution story lines."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path
import re

from fastapi.testclient import TestClient
import pytest

from config import settings
import database
from main import app


def _assert_clean_story(story: list[str]) -> None:
    assert len(story) >= 1
    for line in story:
        assert "reliable" not in line.lower()
        assert "{" not in line
        assert "None" not in line
        assert "undefined" not in line
        assert re.search(r"\bnan\b", line.lower()) is None
        assert all(ord(ch) < 0x2190 for ch in line), f"Disallowed char in: {line}"


def test_story_lines_across_scenarios(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    test_db = tmp_path / "story_test.db"
    monkeypatch.setattr(database, "settings", replace(settings, db_path=test_db))

    with TestClient(app) as client:
        hdrs = {"X-Forwarded-For": "10.42.0.1"}
        # 1. Escalation without calculator
        assert client.post("/api/policy/reset").status_code == 200
        r1 = client.post(
            "/api/infer",
            headers=hdrs,
            json={
                "query": "Maybe it is unclear whether this edge case should escalate?",
                "budget_preference": 0.0,
                "force_simulation": True,
            },
        )
        assert r1.status_code == 200
        s1 = r1.json()["story"]
        _assert_clean_story(s1)
        assert any("passed up" in line for line in s1)
        assert all("calculator" not in line.lower() for line in s1)

        # 2. High-risk math + simulated verifier
        assert client.post("/api/policy/reset").status_code == 200
        r2 = client.post(
            "/api/infer",
            headers=hdrs,
            json={
                "query": "Calculate 15% of 2400 and verify the financial compliance impact.",
                "force_simulation": True,
            },
        )
        assert r2.status_code == 200
        s2 = r2.json()["story"]
        _assert_clean_story(s2)
        assert any("15% of 2400 = 360" in line for line in s2)
        assert any("not independently checked" in line for line in s2)

        # 3. Simple factual query (no escalation) + cache hit on repeat
        assert client.post("/api/policy/reset").status_code == 200
        r3 = client.post(
            "/api/infer",
            headers=hdrs,
            json={
                "query": "What is the capital of France?",
                "force_simulation": True,
            },
        )
        assert r3.status_code == 200
        s3 = r3.json()["story"]
        _assert_clean_story(s3)
        assert any("confident enough" in line for line in s3)
        assert all("passed up" not in line for line in s3)

        r3_cached = client.post(
            "/api/infer",
            headers=hdrs,
            json={
                "query": "What is the capital of France?",
                "force_simulation": True,
            },
        )
        assert r3_cached.status_code == 200
        s3_cached = r3_cached.json()["story"]
        _assert_clean_story(s3_cached)
        assert s3_cached == [
            "This exact question was answered before, so the saved answer was reused instantly at no cost."
        ]

        # 4. Policy RAG query
        assert client.post("/api/policy/reset").status_code == 200
        r4 = client.post(
            "/api/infer",
            headers=hdrs,
            json={
                "query": "Summarize the PTO annual leave carryover limit from our policy.",
                "force_simulation": True,
            },
        )
        assert r4.status_code == 200
        s4 = r4.json()["story"]
        _assert_clean_story(s4)
        assert any(
            line.startswith("Looked up:") and "Leave" in line for line in s4
        )
