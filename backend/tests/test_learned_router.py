"""Feature F3 verification tests for the trainable LogisticRegression router."""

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
import learned_router as learned_router_mod
import main as main_mod
from main import app


def test_learned_router_training_and_inference(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    test_db = tmp_path / "learned_router.db"
    test_model = tmp_path / "router.pkl"
    monkeypatch.setattr(database, "settings", replace(settings, db_path=test_db))
    monkeypatch.setattr(learned_router_mod, "DEFAULT_MODEL_PATH", test_model)
    monkeypatch.setattr(learned_router_mod, "_cached_bundle", None)
    monkeypatch.setattr(learned_router_mod, "_cached_mtime", None)
    monkeypatch.setattr(learned_router_mod, "_cached_path", None)
    database.init_db(test_db)

    # Seed 60 synthetic traces (20 fast, 20 moderate, 20 high_risk)
    samples = []
    for i in range(20):
        samples.append((f"What is the capital of country {i}?", "fast"))
        samples.append((f"What is our refund policy and leave quota rule {i}?", "moderate"))
        samples.append((f"Calculate 15% of {2400 + i} and verify financial compliance.", "high_risk"))

    with database.db_session(test_db) as conn:
        for idx, (query, route) in enumerate(samples):
            conn.execute(
                """
                INSERT INTO traces (
                    id, timestamp, query, route, complexity, confidence, escalated,
                    total_latency_ms, total_cost_usd, tokens_used, cache_hit, verified,
                    steps_json, baseline_json
                )
                VALUES (?, '2026-12-05T00:00:00Z', ?, ?, 0.5, 0.9, 0, 120.0, 0.0001, 50, 0, 1, '[]', '{}')
                """,
                (f"seed-{idx}", query, route),
            )

    main_mod.limiter._storage.reset()
    try:
        with TestClient(app) as client:
            train_resp = client.post("/api/router/train")
            assert train_resp.status_code == 200
            train_body = train_resp.json()
            assert train_body["trained"] is True
            assert train_body["samples"] == 60
            assert train_body["accuracy_cv"] > 0.7
            assert len(train_body["confusion_matrix"]) == 3
            assert test_model.exists()

            status_resp = client.get("/api/router/status")
            assert status_resp.status_code == 200
            assert status_resp.json()["trained"] is True

            infer_resp = client.post(
                "/api/infer",
                json={"query": "What is the capital of country 5?", "force_simulation": True},
            )
            assert infer_resp.status_code == 200
            signals = infer_resp.json()["complexity"]["signals"]
            assert any(s.startswith("learned_router:") for s in signals)
    finally:
        main_mod.limiter._storage.reset()
