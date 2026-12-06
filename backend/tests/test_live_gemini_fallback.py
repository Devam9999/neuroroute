from dataclasses import replace
from pathlib import Path
import sys
from types import SimpleNamespace

from fastapi.testclient import TestClient
import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from config import settings  # noqa: E402
import database  # noqa: E402
import llm_client as llm_client_mod  # noqa: E402
from main import app  # noqa: E402

HEADERS = {"X-Forwarded-For": "10.60.0.1"}


class _FakeRateLimitError(Exception):
    def __init__(self, message: str = "429 RESOURCE_EXHAUSTED", code: int = 429) -> None:
        super().__init__(message)
        self.code = code


def _fake_response(text: str):
    return SimpleNamespace(
        text=text,
        usage_metadata=SimpleNamespace(prompt_token_count=30, candidates_token_count=20),
    )


def test_429_retries_once_on_flash_lite_and_stays_live(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[str] = []

    def fake_generate_content(*, model: str, contents: str, config=None):
        calls.append(model)
        if len(calls) == 1:
            raise _FakeRateLimitError("429 quota exceeded", code=429)
        return _fake_response("Live fallback reply from flash-lite.")

    fake_client = SimpleNamespace(
        models=SimpleNamespace(generate_content=fake_generate_content)
    )
    monkeypatch.setattr(llm_client_mod.llm_client, "_client", fake_client)

    monkeypatch.setattr(
        llm_client_mod,
        "settings",
        replace(settings, gemini_api_key="test-key", force_simulation=False, confidence_method="heuristic"),
    )

    res = llm_client_mod.llm_client.generate(
        prompt="Explain the refund policy.",
        tier="complex",
        force_simulation=False,
        simulate_delay=False,
    )

    assert res.execution_mode == "live"
    assert res.model_id == "gemini-2.5-flash-lite"
    assert calls == ["gemini-2.5-flash", "gemini-2.5-flash-lite"]


def test_always_429_falls_back_to_builtin_engine(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    test_db = tmp_path / "test_429_fallback.db"
    monkeypatch.setattr(database, "settings", replace(settings, db_path=test_db))
    database.init_db()

    def always_429(*, model: str, contents: str, config=None):
        raise _FakeRateLimitError("429 quota exceeded", code=429)

    fake_client = SimpleNamespace(models=SimpleNamespace(generate_content=always_429))
    monkeypatch.setattr(llm_client_mod.llm_client, "_client", fake_client)
    monkeypatch.setattr(
        llm_client_mod,
        "settings",
        replace(settings, gemini_api_key="test-key", force_simulation=False),
    )

    with TestClient(app) as client:
        resp = client.post(
            "/api/infer",
            json={"query": "What is the capital of France?", "budget_preference": 0.5},
            headers=HEADERS,
        )

    assert resp.status_code == 200
    data = resp.json()
    assert data["execution_mode"] == "simulated"
    assert "Paris" in data["answer"]
    assert data["fallback_reason"] is not None
    assert "429" in data["fallback_reason"]


def test_model_complex_env_var_changes_model_used(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[str] = []

    def fake_generate_content(*, model: str, contents: str, config=None):
        calls.append(model)
        return _fake_response("Live complex response.")

    fake_client = SimpleNamespace(
        models=SimpleNamespace(generate_content=fake_generate_content)
    )
    monkeypatch.setattr(llm_client_mod.llm_client, "_client", fake_client)

    monkeypatch.setenv("MODEL_COMPLEX", "gemini-2.5-pro")
    monkeypatch.setattr(
        llm_client_mod,
        "settings",
        replace(settings, gemini_api_key="test-key", force_simulation=False, confidence_method="heuristic"),
    )

    res = llm_client_mod.llm_client.generate(
        prompt="Analyze complex trade-offs.",
        tier="complex",
        force_simulation=False,
        simulate_delay=False,
    )

    assert res.execution_mode == "live"
    assert res.model_id == "gemini-2.5-pro"
    assert calls == ["gemini-2.5-pro"]
