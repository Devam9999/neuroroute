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


@pytest.fixture(autouse=True)
def _clear_404_cache(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MODEL_FAST", "gemini-3.5-flash-lite")
    monkeypatch.setenv("MODEL_MODERATE", "gemini-3.5-flash")
    monkeypatch.setenv("MODEL_COMPLEX", "gemini-3.5-flash")
    monkeypatch.setenv("MODEL_VERIFIER", "gemini-3.5-flash-lite")
    llm_client_mod._MODEL_404_UNTIL.clear()
    yield
    llm_client_mod._MODEL_404_UNTIL.clear()


class _FakeApiError(Exception):
    def __init__(self, message: str, code: int) -> None:
        super().__init__(message)
        self.code = code


def _fake_response(text: str):
    return SimpleNamespace(
        text=text,
        usage_metadata=SimpleNamespace(prompt_token_count=30, candidates_token_count=20),
    )


def test_429_retries_once_on_model_fast_and_stays_live(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[str] = []
    monkeypatch.setattr(llm_client_mod.time, "sleep", lambda _s: None)

    def fake_generate_content(*, model: str, contents: str, config=None):
        calls.append(model)
        if len(calls) <= 2:
            raise _FakeApiError("429 quota exceeded", code=429)
        return _fake_response("Live fallback reply from model_fast.")

    fake_client = SimpleNamespace(
        models=SimpleNamespace(generate_content=fake_generate_content)
    )
    monkeypatch.setattr(llm_client_mod.llm_client, "_client", fake_client)

    monkeypatch.setattr(
        llm_client_mod,
        "settings",
        replace(
            settings,
            gemini_api_key="test-key",
            force_simulation=False,
            confidence_method="heuristic",
        ),
    )

    res = llm_client_mod.llm_client.generate(
        prompt="Explain the refund policy.",
        tier="complex",
        force_simulation=False,
        simulate_delay=False,
    )

    assert res.execution_mode == "live"
    assert res.model_id == "gemini-3.5-flash-lite"
    assert calls == ["gemini-3.5-flash", "gemini-3.5-flash", "gemini-3.5-flash-lite"]


def test_404_on_complex_retries_on_model_fast_and_skips_on_second_call(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[str] = []

    def fake_generate_content(*, model: str, contents: str, config=None):
        calls.append(model)
        if model == "gemini-3.5-flash":
            raise _FakeApiError("404 NOT_FOUND", code=404)
        return _fake_response("Live reply from model_fast.")

    fake_client = SimpleNamespace(
        models=SimpleNamespace(generate_content=fake_generate_content)
    )
    monkeypatch.setattr(llm_client_mod.llm_client, "_client", fake_client)
    monkeypatch.setattr(
        llm_client_mod,
        "settings",
        replace(
            settings,
            gemini_api_key="test-key",
            force_simulation=False,
            confidence_method="heuristic",
        ),
    )

    first = llm_client_mod.llm_client.generate(
        prompt="Analyze complex trade-offs.",
        tier="complex",
        force_simulation=False,
        simulate_delay=False,
    )
    assert first.execution_mode == "live"
    assert first.model_id == "gemini-3.5-flash-lite"
    assert calls == ["gemini-3.5-flash", "gemini-3.5-flash-lite"]

    calls.clear()
    second = llm_client_mod.llm_client.generate(
        prompt="Analyze another complex question.",
        tier="complex",
        force_simulation=False,
        simulate_delay=False,
    )
    assert second.execution_mode == "live"
    assert second.model_id == "gemini-3.5-flash-lite"
    assert calls == ["gemini-3.5-flash-lite"]


def test_always_429_falls_back_to_builtin_engine(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    test_db = tmp_path / "test_429_fallback.db"
    monkeypatch.setattr(database, "settings", replace(settings, db_path=test_db))
    database.init_db()

    def always_429(*, model: str, contents: str, config=None):
        raise _FakeApiError("429 quota exceeded", code=429)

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
        replace(
            settings,
            gemini_api_key="test-key",
            force_simulation=False,
            confidence_method="heuristic",
        ),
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


def test_benchmark_runs_simulated_even_with_live_key_configured(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    test_db = tmp_path / "test_benchmark_sim_only.db"
    monkeypatch.setattr(database, "settings", replace(settings, db_path=test_db))
    database.init_db()

    live_calls: list[str] = []

    def fail_if_called(*, model: str, contents: str, config=None):
        live_calls.append(model)
        raise AssertionError("Benchmark must not call live Gemini API")

    fake_client = SimpleNamespace(models=SimpleNamespace(generate_content=fail_if_called))
    monkeypatch.setattr(llm_client_mod.llm_client, "_client", fake_client)
    monkeypatch.setattr(
        llm_client_mod,
        "settings",
        replace(settings, gemini_api_key="test-key", force_simulation=False),
    )

    with TestClient(app) as client:
        resp = client.post(
            "/api/benchmark",
            json={"force_simulation": False},
            headers=HEADERS,
        )

    assert resp.status_code == 200
    data = resp.json()
    assert data["execution_mode"] == "simulated"
    assert data["accuracy_pct"] == 100.0
    assert live_calls == []


def test_live_general_question_stays_fast_without_escalation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    test_db = tmp_path / "test_live_fast.db"
    monkeypatch.setattr(database, "settings", replace(settings, db_path=test_db))
    database.init_db()

    def fake_generate_content(*, model: str, contents: str, config=None):
        return _fake_response("Gandhinagar is the capital of Gujarat, known for Akshardham and green avenues.")

    fake_client = SimpleNamespace(
        models=SimpleNamespace(generate_content=fake_generate_content)
    )
    monkeypatch.setattr(llm_client_mod.llm_client, "_client", fake_client)
    monkeypatch.setattr(
        llm_client_mod,
        "settings",
        replace(settings, gemini_api_key="test-key", force_simulation=False),
    )

    with TestClient(app) as client:
        client.post("/api/policy/reset", headers=HEADERS)
        resp = client.post(
            "/api/infer",
            json={"query": "Tell me 5 facts about Gandhinagar", "budget_preference": 0.5},
            headers=HEADERS,
        )

    assert resp.status_code == 200
    data = resp.json()
    assert data["execution_mode"] == "live"
    assert data["route"] == "fast"
    assert data["confidence"] >= 0.75
    assert data["escalated"] is False


def test_live_fast_hedging_escalates_directly_to_high_risk_when_no_docs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    test_db = tmp_path / "test_live_hedge_skip_moderate.db"
    monkeypatch.setattr(database, "settings", replace(settings, db_path=test_db))
    database.init_db()

    def fake_generate_content(*, model: str, contents: str, config=None):
        if "strict verification auditor" in contents.lower():
            return _fake_response('{"verdict":"pass","reason":"Answer is consistent."}')
        if model == "gemini-3.5-flash-lite":
            return _fake_response("I'm not sure about that detail.")
        return _fake_response("Detailed verified analysis.")

    fake_client = SimpleNamespace(
        models=SimpleNamespace(generate_content=fake_generate_content)
    )
    monkeypatch.setattr(llm_client_mod.llm_client, "_client", fake_client)
    monkeypatch.setattr(
        llm_client_mod,
        "settings",
        replace(settings, gemini_api_key="test-key", force_simulation=False),
    )

    with TestClient(app) as client:
        client.post("/api/policy/reset", headers=HEADERS)
        resp = client.post(
            "/api/infer",
            json={"query": "Tell me 5 facts about Gandhinagar", "budget_preference": 0.5},
            headers=HEADERS,
        )

    assert resp.status_code == 200
    data = resp.json()
    assert data["initial_route"] == "fast"
    assert data["escalated"] is True
    assert data["route"] == "high_risk"
    assert not any(s["tier"] == "moderate" for s in data["steps"])
    assert data["verifier_verdict"] == "PASS: Answer is consistent."


def test_verifier_json_parsing_variants() -> None:
    parse = llm_client_mod.LLMClient._parse_verifier_json

    v1, s1, r1 = parse('{"verdict":"pass","reason":"Matches calculator output."}')
    assert v1 == "pass" and s1 <= 0.95 and r1 == "Matches calculator output."

    v2, s2, r2 = parse('```json\n{"verdict": "fail", "reason": "Unsupported claim.", "score": 0.99}\n```')
    assert v2 == "fail" and s2 <= 0.95 and r2 == "Unsupported claim."

    v3, s3, r3 = parse("not valid json at all!!!")
    assert v3 == "pass" and s3 <= 0.95 and r3 == "Checker reply could not be parsed"


def test_complex_503_fallback_with_live_verifier_is_mixed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("FORCE_SIMULATION", "1")
    monkeypatch.setattr(llm_client_mod.time, "sleep", lambda _s: None)
    test_db = tmp_path / "test_mixed_provenance.db"
    monkeypatch.setattr(database, "settings", replace(settings, db_path=test_db))
    database.init_db()

    def fake_generate_content(*, model: str, contents: str, config=None):
        if "strict verification auditor" in str(contents).lower():
            return _fake_response('{"verdict":"pass","reason":"Answer matches the question."}')
        raise _FakeApiError("503 UNAVAILABLE", code=503)

    fake_client = SimpleNamespace(
        models=SimpleNamespace(generate_content=fake_generate_content)
    )
    monkeypatch.setattr(llm_client_mod.llm_client, "_client", fake_client)
    monkeypatch.setattr(
        llm_client_mod,
        "settings",
        replace(settings, gemini_api_key="test-key", force_simulation=False),
    )

    with TestClient(app) as client:
        client.post("/api/policy/reset", headers=HEADERS)
        resp = client.post(
            "/api/infer",
            json={
                "query": "Calculate 15% of 2400 and verify the financial compliance impact.",
                "budget_preference": 0.5,
            },
            headers={"X-Forwarded-For": "10.60.0.11"},
        )

    assert resp.status_code == 200
    data = resp.json()
    assert data["execution_mode"] == "mixed"
    assert data["answer_source"] == "built_in_engine"
    assert data["verifier_mode"] == "live"
    assert "Careful analysis" in data["fallback_steps"]


def test_complex_429_succeeds_on_same_model_retry(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[str] = []
    monkeypatch.setattr(llm_client_mod.time, "sleep", lambda _s: None)

    def fake_generate_content(*, model: str, contents: str, config=None):
        calls.append(model)
        if len(calls) == 1:
            raise _FakeApiError("429 quota exceeded", code=429)
        return _fake_response("Careful analysis succeeded on retry.")

    fake_client = SimpleNamespace(
        models=SimpleNamespace(generate_content=fake_generate_content)
    )
    monkeypatch.setattr(llm_client_mod.llm_client, "_client", fake_client)
    monkeypatch.setattr(
        llm_client_mod,
        "settings",
        replace(
            settings,
            gemini_api_key="test-key",
            force_simulation=False,
            confidence_method="heuristic",
        ),
    )

    res = llm_client_mod.llm_client.generate(
        prompt="Analyze compliance impact.",
        tier="complex",
        force_simulation=False,
        simulate_delay=False,
    )
    assert res.execution_mode == "live"
    assert res.model_id == "gemini-3.5-flash"
    assert calls == ["gemini-3.5-flash", "gemini-3.5-flash"]


def test_partial_answer_caps_confidence_and_marks_partial(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("FORCE_SIMULATION", "1")
    test_db = tmp_path / "test_partial_conf.db"
    monkeypatch.setattr(database, "settings", replace(settings, db_path=test_db))
    database.init_db()

    def fake_generate_content(*, model: str, contents: str, config=None):
        if "strict verification auditor" in str(contents).lower():
            return _fake_response('{"verdict":"pass","score":0.92,"reason":"Consistent answer."}')
        return _fake_response("Standard refunds apply within 30 days; 40 days is not covered by the policy.")

    fake_client = SimpleNamespace(
        models=SimpleNamespace(generate_content=fake_generate_content)
    )
    monkeypatch.setattr(llm_client_mod.llm_client, "_client", fake_client)
    monkeypatch.setattr(
        llm_client_mod,
        "settings",
        replace(settings, gemini_api_key="test-key", force_simulation=False),
    )

    with TestClient(app) as client:
        client.post("/api/policy/reset", headers=HEADERS)
        resp = client.post(
            "/api/infer",
            json={"query": "What is the capital of France?", "budget_preference": 0.5},
            headers={"X-Forwarded-For": "10.60.0.12"},
        )

    assert resp.status_code == 200
    data = resp.json()
    assert data["confidence"] <= 0.70
    assert data["answer_completeness"] == "partial"


def test_verifier_reason_containing_tool_context_is_sanitized() -> None:
    parse = llm_client_mod.LLMClient._parse_verifier_json
    verdict, _score, reason = parse(
        '{"verdict":"pass","reason":"accurately reflects the lack of tool context"}'
    )
    assert verdict == "pass"
    assert "tool" not in reason.lower()
    assert "context" not in reason.lower()
    assert reason == "The answer is consistent with the question and sources."


def test_client_for_caches_per_timeout(monkeypatch: pytest.MonkeyPatch) -> None:
    created: list[int] = []

    class FakeGenaiClient:
        def __init__(self, *, api_key: str, http_options=None) -> None:
            self.api_key = api_key
            self.timeout_ms = getattr(http_options, "timeout", None)
            created.append(self.timeout_ms)

    monkeypatch.setattr(llm_client_mod.genai, "Client", FakeGenaiClient)
    monkeypatch.setattr(
        llm_client_mod,
        "settings",
        replace(settings, gemini_api_key="test-key", force_simulation=False),
    )
    client = llm_client_mod.LLMClient()
    c15 = client._client_for(15)
    c45_a = client._client_for(45)
    c45_b = client._client_for(45)

    assert c15 is not c45_a
    assert c45_a is c45_b
    assert c15.timeout_ms == 15000
    assert c45_a.timeout_ms == 45000


def test_timeout_does_not_block_past_sdk_timeout(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import time as real_time

    class FakeGenaiClient:
        def __init__(self, *, api_key: str, http_options=None) -> None:
            self.timeout_s = getattr(http_options, "timeout", 20000) / 1000.0
            self.models = SimpleNamespace(generate_content=self._gen)

        def _gen(self, **_kwargs):
            sleep_for = 2.0
            if self.timeout_s < sleep_for:
                real_time.sleep(self.timeout_s)
                raise TimeoutError("SDK HTTP timeout")
            real_time.sleep(sleep_for)
            return _fake_response("Too slow")

    monkeypatch.setattr(llm_client_mod.genai, "Client", FakeGenaiClient)
    monkeypatch.setattr(
        llm_client_mod,
        "settings",
        replace(settings, gemini_api_key="test-key", force_simulation=False),
    )

    client = llm_client_mod.LLMClient()
    t0 = real_time.perf_counter()
    with pytest.raises(TimeoutError, match="SDK HTTP timeout"):
        client._call_with_timeout(
            {"model": "gemini-3.5-flash-lite", "contents": "Quick check"},
            timeout_s=1.0,
        )
    elapsed = real_time.perf_counter() - t0

    assert elapsed < 1.5


def test_complex_and_verifier_use_tier_timeouts(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen_timeouts: list[float] = []

    class FakeGenaiClient:
        def __init__(self, *, api_key: str, http_options=None) -> None:
            self.timeout_s = getattr(http_options, "timeout", 0) / 1000.0
            self.models = SimpleNamespace(generate_content=self._gen)

        def _gen(self, *, contents, **_kwargs):
            seen_timeouts.append(self.timeout_s)
            if "strict verification auditor" in str(contents).lower():
                return _fake_response('{"verdict":"pass","reason":"Looks good."}')
            return _fake_response("Complex answer.")

    monkeypatch.setattr(llm_client_mod.genai, "Client", FakeGenaiClient)
    monkeypatch.setattr(
        llm_client_mod,
        "settings",
        replace(
            settings,
            gemini_api_key="test-key",
            force_simulation=False,
            confidence_method="heuristic",
        ),
    )

    client = llm_client_mod.LLMClient()
    gen_res = client.generate(
        prompt="Analyze complex trade-offs.",
        tier="complex",
        force_simulation=False,
        simulate_delay=False,
    )
    ver_res = client.verify(
        query="Analyze complex trade-offs.",
        answer="Complex answer.",
        force_simulation=False,
        simulate_delay=False,
    )

    assert gen_res.execution_mode == "live"
    assert ver_res.execution_mode == "live"
    assert seen_timeouts == [45.0, 30.0]


def test_verifier_fails_sets_failed_mode_and_caps_confidence(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("FORCE_SIMULATION", "1")
    test_db = tmp_path / "test_verifier_failed.db"
    monkeypatch.setattr(database, "settings", replace(settings, db_path=test_db))
    database.init_db()

    def fake_generate_content(*, model: str, contents: str, config=None):
        if "strict verification auditor" in str(contents).lower():
            raise _FakeApiError("503 UNAVAILABLE", code=503)
        return _fake_response("Careful analysis completed.")

    fake_client = SimpleNamespace(
        models=SimpleNamespace(generate_content=fake_generate_content)
    )
    monkeypatch.setattr(llm_client_mod.llm_client, "_client", fake_client)
    monkeypatch.setattr(
        llm_client_mod,
        "settings",
        replace(settings, gemini_api_key="test-key", force_simulation=False),
    )

    with TestClient(app) as client:
        client.post("/api/policy/reset", headers=HEADERS)
        resp = client.post(
            "/api/infer",
            json={
                "query": "Calculate 15% of 2400 and verify the financial compliance impact.",
                "budget_preference": 0.5,
            },
            headers={"X-Forwarded-For": "10.60.0.21"},
        )

    assert resp.status_code == 200
    data = resp.json()
    assert data["verifier_mode"] == "failed"
    assert data["verified"] is False
    assert data["verifier_verdict"] is None
    assert data["confidence"] <= 0.80


def test_verifier_live_fail_verdict_sets_found_issues(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("FORCE_SIMULATION", "1")
    test_db = tmp_path / "test_verifier_fail_verdict.db"
    monkeypatch.setattr(database, "settings", replace(settings, db_path=test_db))
    database.init_db()

    def fake_generate_content(*, model: str, contents: str, config=None):
        if "strict verification auditor" in str(contents).lower():
            return _fake_response('{"verdict":"fail","score":0.42,"reason":"Missing deadline detail."}')
        return _fake_response("Draft answer without deadline.")

    fake_client = SimpleNamespace(
        models=SimpleNamespace(generate_content=fake_generate_content)
    )
    monkeypatch.setattr(llm_client_mod.llm_client, "_client", fake_client)
    monkeypatch.setattr(
        llm_client_mod,
        "settings",
        replace(settings, gemini_api_key="test-key", force_simulation=False),
    )

    with TestClient(app) as client:
        client.post("/api/policy/reset", headers=HEADERS)
        resp = client.post(
            "/api/infer",
            json={
                "query": "Calculate 15% of 2400 and verify the financial compliance impact.",
                "budget_preference": 0.5,
            },
            headers={"X-Forwarded-For": "10.60.0.22"},
        )

    assert resp.status_code == 200
    data = resp.json()
    assert data["verifier_mode"] == "live"
    assert data["verified"] is False
    assert data["verifier_verdict"].startswith("FAIL:")


def test_max_tokens_finish_trims_to_sentence_end(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fake_generate_content(*, model: str, contents: str, config=None):
        return SimpleNamespace(
            text="First complete sentence. Second complete sentence. Cut off mid",
            candidates=[SimpleNamespace(finish_reason="MAX_TOKENS")],
            usage_metadata=SimpleNamespace(prompt_token_count=30, candidates_token_count=50),
        )

    fake_client = SimpleNamespace(
        models=SimpleNamespace(generate_content=fake_generate_content)
    )
    monkeypatch.setattr(llm_client_mod.llm_client, "_client", fake_client)
    monkeypatch.setattr(
        llm_client_mod,
        "settings",
        replace(
            settings,
            gemini_api_key="test-key",
            force_simulation=False,
            confidence_method="heuristic",
        ),
    )

    res = llm_client_mod.llm_client.generate(
        prompt="Explain compliance rules.",
        tier="complex",
        force_simulation=False,
        simulate_delay=False,
    )
    assert res.text == "First complete sentence. Second complete sentence. (Answer shortened.)"


def test_refund_question_prompt_contains_doc_grounding(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("FORCE_SIMULATION", "1")
    test_db = tmp_path / "test_refund_prompt.db"
    monkeypatch.setattr(database, "settings", replace(settings, db_path=test_db))
    database.init_db()

    captured_prompts: list[str] = []

    def fake_generate_content(*, model: str, contents: str, config=None):
        text_in = str(contents)
        captured_prompts.append(text_in)
        if "strict verification auditor" in text_in.lower():
            return _fake_response('{"verdict":"pass","score":0.9,"reason":"Grounded in policy."}')
        return _fake_response("Grounded answer [Refund Rules].")

    fake_client = SimpleNamespace(
        models=SimpleNamespace(generate_content=fake_generate_content)
    )
    monkeypatch.setattr(llm_client_mod.llm_client, "_client", fake_client)
    monkeypatch.setattr(
        llm_client_mod,
        "settings",
        replace(settings, gemini_api_key="test-key", force_simulation=False),
    )

    with TestClient(app) as client:
        client.post("/api/policy/reset", headers=HEADERS)
        resp = client.post(
            "/api/infer",
            json={
                "query": "Can I get a refund if I cancelled after the deadline but the product was faulty?",
                "budget_preference": 0.5,
            },
            headers={"X-Forwarded-For": "10.60.0.23"},
        )

    assert resp.status_code == 200
    assert any("Answer ONLY from the company documents" in p for p in captured_prompts)
