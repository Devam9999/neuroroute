"""Task 1.2 verification tests for AST sandbox resource-exhaustion hardening."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path
import sys
import time

from fastapi.testclient import TestClient
import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from config import settings
import database
from main import app
from sandbox import evaluate_expression


@pytest.mark.parametrize(
    "expr",
    [
        "sum([1]*10**9)",
        "[1]*10**9",
        "(9**99)**99",
        "9**9**9",
        "10/0",
        "__import__('os')",
        "().__class__",
    ],
)
def test_sandbox_blocks_abuse_quickly(expr: str) -> None:
    start = time.perf_counter()
    res = evaluate_expression(expr)
    elapsed = time.perf_counter() - start
    assert res["success"] is False
    assert res["result"] is None
    assert elapsed < 1.5


def test_sandbox_benchmark_expressions_still_work() -> None:
    assert evaluate_expression("15% of 2400")["result"] == 360.0
    assert evaluate_expression("(12500 * 0.18) + 450")["result"] == 2700.0
    assert evaluate_expression("10000 * (1 + 0.08) ** 5")["result"] == 14693.280768
    assert evaluate_expression("sqrt(144) * 25 + 150")["result"] == 450.0


def test_sandbox_large_int_serializes_as_str() -> None:
    res = evaluate_expression("10**40")
    assert res["success"] is True
    assert isinstance(res["result"], str)
    assert res["result"] == str(10**40)


def test_infer_handles_sandbox_abuse_quickly(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    test_db = tmp_path / "sandbox_abuse.db"
    monkeypatch.setattr(database, "settings", replace(settings, db_path=test_db))

    start = time.perf_counter()
    with TestClient(app) as client:
        resp = client.post(
            "/api/infer",
            json={
                "query": "Calculate sum([1]*10**9) and verify",
                "force_simulation": True,
            },
        )
    elapsed = time.perf_counter() - start
    assert resp.status_code == 200
    assert elapsed < 2.0
