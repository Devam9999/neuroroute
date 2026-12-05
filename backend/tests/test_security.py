"""Task 2.3 verification tests for rate limiting and admin key authentication."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path
import sys

from fastapi.testclient import TestClient
import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import config as config_mod
from config import settings
import database
import llm_client as llm_client_mod
import main as main_mod
from main import app


def test_rate_limit_returns_429_when_exceeded(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    test_db = tmp_path / "rate_limit.db"
    monkeypatch.setattr(database, "settings", replace(settings, db_path=test_db))
    monkeypatch.setattr(
        config_mod, "settings", replace(settings, infer_rate="2/minute")
    )
    main_mod.limiter._storage.reset()

    try:
        with TestClient(app) as client:
            headers = {"X-Forwarded-For": "203.0.113.10"}
            r1 = client.post(
                "/api/infer",
                json={"query": "What is 2 + 2?", "force_simulation": True},
                headers=headers,
            )
            r2 = client.post(
                "/api/infer",
                json={"query": "What is 3 + 3?", "force_simulation": True},
                headers=headers,
            )
            r3 = client.post(
                "/api/infer",
                json={"query": "What is 4 + 4?", "force_simulation": True},
                headers=headers,
            )
        assert r1.status_code == 200
        assert r2.status_code == 200
        assert r3.status_code == 429
    finally:
        main_mod.limiter._storage.reset()


def test_admin_endpoints_require_valid_key_when_configured(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    test_db = tmp_path / "admin_auth.db"
    monkeypatch.setattr(database, "settings", replace(settings, db_path=test_db))
    monkeypatch.setattr(
        config_mod,
        "settings",
        replace(settings, admin_api_key="super-secret-key"),
    )
    monkeypatch.setattr(
        llm_client_mod,
        "settings",
        replace(settings, gemini_api_key="test-key", force_simulation=False),
    )
    main_mod.limiter._storage.reset()

    try:
        with TestClient(app) as client:
            assert client.post("/api/policy/reset").status_code == 401
            assert client.delete("/api/cache").status_code == 401
            assert client.post("/api/benchmark", json={}).status_code == 401

            bad_headers = {"X-Admin-Key": "wrong-key"}
            assert (
                client.post("/api/policy/reset", headers=bad_headers).status_code == 401
            )

            ok_headers = {"X-Admin-Key": "super-secret-key"}
            assert (
                client.post("/api/policy/reset", headers=ok_headers).status_code == 200
            )
            assert client.delete("/api/cache", headers=ok_headers).status_code == 200
    finally:
        main_mod.limiter._storage.reset()
