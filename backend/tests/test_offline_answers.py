"""Tests for the deterministic offline answer engine (no live LLM)."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from fastapi.testclient import TestClient
import pytest

from config import settings
import database
from main import app
from offline_answers import answer_conversion, answer_from_docs
from schemas import RagSource


def test_offline_answers_end_to_end(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    test_db = tmp_path / "offline_answers.db"
    monkeypatch.setattr(database, "settings", replace(settings, db_path=test_db))

    cases = [
        ("What is the capital of France?", lambda a: "Paris" in a),
        ("Convert 100 Celsius to Fahrenheit.", lambda a: "212" in a),
        ("What is 17 * 23?", lambda a: "391" in a),
        ("What does JSON stand for?", lambda a: "JavaScript Object Notation" in a),
        (
            "Summarize the PTO annual leave carryover limit from our policy.",
            lambda a: (
                a.startswith("According to")
                and "leave_policy.md" in a
                and "Carryover" in a
                and "Bereavement" not in a
            ),
        ),
        (
            "Calculate 15% of 2400 and verify the financial compliance impact.",
            lambda a: "360" in a,
        ),
        ("Explain the meaning of life in detail", lambda a: "offline" in a.lower()),
    ]

    with TestClient(app) as client:
        for query, check_fn in cases:
            resp = client.post(
                "/api/infer",
                json={"query": query, "force_simulation": True},
            )
            assert resp.status_code == 200
            body = resp.json()
            ans = body["answer"]
            assert "[Simulated" not in ans
            assert check_fn(ans), f"Unexpected answer for '{query}': {ans}"


def test_answer_conversion_units() -> None:
    assert "212 °F" in (answer_conversion("Convert 100 Celsius to Fahrenheit.") or "")
    assert "0 °C" in (answer_conversion("Convert 32 Fahrenheit to Celsius") or "")
    assert "62.14 miles" in (answer_conversion("Convert 100 km to miles") or "")
    assert "22.05 lb" in (answer_conversion("10 kg to pounds") or "")
    assert "32.81 ft" in (answer_conversion("10 meters to feet") or "")
    assert answer_conversion("No unit here") is None


def test_answer_from_docs_threshold_behavior() -> None:
    weak_only = [
        RagSource(
            doc_id="weak.md",
            title="Weak Doc",
            score=0.20,
            snippet="Unrelated snippet that should be ignored.",
        )
    ]
    assert "couldn't find this in the company documents" in answer_from_docs(
        "What is the PTO carryover limit?", weak_only
    )

    strong = [
        RagSource(
            doc_id="leave_policy.md",
            title="Leave Policy",
            score=0.65,
            snippet="- **Carryover:** Up to 5 unused PTO days carry over.",
        )
    ]
    ans = answer_from_docs("PTO carryover days", strong)
    assert ans.startswith("According to Leave Policy (leave_policy.md):")
    assert "**" not in ans
    assert "5 unused PTO days" in ans
