# NeuroRoute — Detailed Engineering & Architecture Report

> **Project:** NeuroRoute: Self-Optimizing AI Inference Architecture  
> **Hackathon / Track:** SpectoV National Hackathon (SNH'26) — Challenge `SNH-AI-02`  
> **Live Frontend:** https://neuroroute-virid.vercel.app  
> **Live Backend:** https://neuroroute-8u3o.onrender.com (`GET /api/health`)

---

## 1. Problem Statement

Traditional AI inference pipelines route every incoming prompt through a **fixed single-path architecture** (`Input -> Heavy Model -> Output`). That design creates two competing failure modes:

1. **Over-provisioning on simple queries:** Trivial factual or formatting prompts (e.g., *"What is the capital of France?"*, *"What is 2 + 2?"*) pay the full token cost and latency of a heavy reasoning model plus verification.
2. **Under-verification on ambiguous or high-risk queries:** Without a calibrated confidence gate, tool-backed verification, or historical adaptation, uncertain responses are returned unchecked—and repeated escalation patterns waste extra model hops on every future request.

**NeuroRoute's goal** is to replace static inference with a self-contained, self-optimizing computational pathway per query that:
- Routes simple queries to a low-latency fast tier (`fast`),
- Grounds domain/policy queries in a **local Markdown knowledge base indexed in memory (TF-IDF)** (`moderate`),
- Protects high-risk math/compliance queries with a hardened AST-sandboxed Python evaluator and a secondary Verifier with real fail/retry authority (`high_risk`),
- Applies **tiered: fast → moderate → high-risk** escalation when confidence falls below `0.75` (capped at 2 hops),
- Learns from historical escalation rates per query category via **two-way windowed EMA adaptation within [0.45, 0.85]**,
- Caches repeat normalized queries with TTL enforcement while skipping live-fallback responses, and
- Quantifies every request and 21-question benchmark run against a **modeled** Fixed Heavy Pipeline baseline (`complex + verifier`).

---

## 2. Project Architecture

### 2.1 End-to-End Execution Pipeline

```text
POST /api/infer (rate-limited via slowapi)
  │
  ▼
[1] Normalized Query Cache (SQLite: query_cache with CACHE_TTL_S)
  ├── HIT  ──► Return cached response (2.4 ms, 0 tokens, $0.00, cache_hit=true)
  └── MISS
       │
       ▼
[2] Complexity & Risk Estimator + RAG Pre-Check (backend/estimator.py, backend/router.py)
       │  Scores query (0.0–1.0) using length, domain keywords, high-risk keywords,
       │  math patterns, trivial arithmetic guard, and budget_preference (0.0–1.0).
       │  Promotes fast -> moderate if top RAG score >= RAG_ROUTE_MIN_SCORE (0.30)
       │  or ownership words ("our", "we", ...) appear with score >= 0.15.
       ▼
[3] Online Policy Engine (backend/policy.py + SQLite: policy_stats, policy_events, policy_history)
       │  Categories: simple, rag_policy, math_logic, ambiguous.
       │  If category dynamic_threshold < 0.75 (and use_learned_policy=True),
       │  promotes initial route directly and sets promoted_by_policy=True.
       ▼
[4] Pre-Model AST Sandbox & Math Translation (backend/sandbox.py, backend/llm_client.py)
       │  Extracts math expressions or translates plain-language math on any route,
       │  guarded by MAX_SEQ_LEN=1000, MAX_POW_EXP=100, MAX_INT_DIGITS=1000, EVAL_TIMEOUT_S=1.0.
       ▼
[5] Pathway Execution (backend/router.py + backend/llm_client.py)
  ├── fast       ──► MODEL_FAST (default gemini-3.5-flash-lite)
  ├── moderate   ──► Local Markdown KB (in-memory TF-IDF) + MODEL_MODERATE (gemini-3.5-flash)
  └── high_risk  ──► Optional RAG + AST Sandbox + MODEL_COMPLEX (gemini-3.5-flash)
                     + Secondary Verifier (MODEL_VERIFIER, max 1 retry on fail)
       │
       ▼
[6] Confidence Gate & Tiered Escalation (tiered: fast -> moderate -> high-risk)
  ├── confidence < 0.75 or ambiguity signal ──► Escalate tier & re-execute (max 2 hops)
  └── confidence >= 0.75 or high_risk       ──► Terminate
       │
       ▼
[7] Persistence & Modeled Baseline Comparison (backend/database.py + backend/pricing.py)
       ├── Record outcome in policy_events & run two-way EMA adaptation within [0.45, 0.85]
       ├── Cache response in query_cache (skipped for live-fallback simulated responses)
       ├── Persist trace in SQLite traces table
       └── Return InferResponse with modeled Fixed Heavy Baseline savings
```

---

## 3. Core Subsystems & Implementation Details

### 3.1 Confidence Scoring (`backend/llm_client.py`, `backend/config.py`)
Confidence scoring is controlled by `CONFIDENCE_METHOD` (`self_consistency | self_rating | heuristic`, default `self_consistency`):
- **`self_consistency` (live mode, `fast` and `moderate` tiers):** Generates `N=2` parallel samples via `ThreadPoolExecutor` at `temperature=0.7`. Compares extracted number sets (if numeric) or token Jaccard similarity, computing `confidence = 0.5 + 0.45 * agreement`, summing tokens, latency, and cost across both samples.
- **`self_rating` (live mode):** Appends `"End your reply with a final line exactly: CONFIDENCE: <0.00-1.00>"` to the system instruction, parses and clamps the rating to `[0.0, 1.0]` (defaulting to `0.6` if missing), and strips that line from the final answer.
- **`heuristic` (and deterministic simulation mode):** Uses deterministic prompt/tier heuristics so offline tests remain reproducible.
- **`high_risk` Verifier Authority:** `LLMClient.verify()` requests strict JSON `{"verdict":"pass|fail","score":0.0-1.0,"issues":"..."}` (or deterministic simulation checks). On `fail`, the router re-runs the heavy model once with reviewer feedback and sets `confidence = verifier.score` and `verified = (verdict == "pass")`.

### 3.2 Online Policy Adaptation (`backend/policy.py`)
- **Categories:** `simple`, `rag_policy`, `math_logic`, `ambiguous`.
- **Adaptation Rule:** **two-way windowed EMA adaptation within [0.45, 0.85]**:
  - Each outcome is appended to `policy_events`.
  - Over the last `POLICY_WINDOW` (default `20`) events (minimum `5` events), an EMA (`alpha=0.2`) of escalation outcomes is computed.
  - If EMA `> 0.25`, `dynamic_threshold` decreases by `0.05`; if EMA `< 0.10`, `dynamic_threshold` increases by `0.05`, clamped to `[0.45, 0.85]`.
  - Every threshold change is recorded in `policy_history` and exposed via `GET /api/policy/history`.
- **Benchmark Isolation:** `run_benchmark_suite()` invokes `run_inference(..., use_learned_policy=False, use_cache=False, learn_policy=False)` so benchmark accuracy (`100.0%` across 19 cases) stays invariant under live policy drift.

### 3.3 RAG Storage & Pricing (`backend/rag.py`, `backend/pricing.py`)
- **RAG storage:** local Markdown & text knowledge base indexed in memory (TF-IDF) over `backend/data/docs/` (`*.md`, `*.txt`), with live upload (`POST /api/docs/upload`) and document listing (`GET /api/docs`) triggering instant index reload.
- **Configurable Models & Pricing:** Model IDs (`MODEL_FAST`, `MODEL_MODERATE`, `MODEL_COMPLEX`, `MODEL_VERIFIER`) are configured via environment variables and priced from `backend/data/pricing.json`.
- **Savings:** Cost and latency savings reported on `/api/infer`, `/api/telemetry`, and `/api/benchmark` (`mode="modeled"`) are **modeled** against `FIXED_HEAVY_BASELINE_*` constants in `backend/pricing.py`, while `POST /api/benchmark` also supports `mode="measured"` A/B execution (`force_route="high_risk"`, reporting real latency/cost and `answer_agreement_pct`).

### 3.4 Phase 3 Production & Interactive Capabilities
- **Semantic Caching (`backend/database.py`, `backend/llm_client.py`):** Embeds queries via Gemini `text-embedding-004` (live) or deterministic 256-d signed feature hashing (simulated) and matches paraphrases at cosine similarity `>= SEMANTIC_CACHE_MIN_SIM` (`0.92`) with numeric, history, and schema guards.
- **Self-Consistency Hallucination Check (`backend/router.py`, `backend/llm_client.py`):** Controlled by `hallucination_check`, emits a `consistency` step with sample texts and agreement score (with deterministic offline disagreement on `"obscure"` queries).
- **Learned Logistic-Regression Router (`backend/learned_router.py`):** Trains a multinomial `LogisticRegression` classifier on non-cache verified traces (`POST /api/router/train`, `GET /api/router/status`), saved to `data/router.pkl` and auto-retrained every `ROUTER_RETRAIN_EVERY` traces.
- **Per-Request Cost & Latency Budgets (`backend/router.py`):** `max_cost_usd` and `max_latency_ms` halt escalation before exceeding budget, emitting a `budget` (`capped`) step and `budget_capped=true`.
- **Multi-Provider Registry with Failover (`backend/providers/`, `backend/data/models.json`):** Supports Gemini, OpenAI-compatible (Ollama/vLLM), and Simulated providers with SQLite-persisted error rate and p95 latency health tracking.
- **SSE Streaming (`POST /api/infer/stream`):** Streams `step`, `token`, and `result` Server-Sent Events consumed incrementally by the Next.js frontend.
- **User Feedback Loop (`POST /api/feedback`):** Captures thumbs-up/down ratings + notes, lowers category threshold by `0.05` (clamped `[0.45, 0.85]`) on missed escalations (`reason="feedback"`), and reports per-category `user_accuracy`.
- **Multi-Turn Session Memory (`backend/database.py`, `backend/router.py`):** Persists `session_messages` in SQLite (last 6 messages / 3 turns), resolves contextual math follow-ups, scopes cache keys, and exposes a compact session thread + `"New chat"` reset in the UI.
- **Structured JSON Schema Output (`backend/llm_client.py`, `backend/router.py`):** Accepts `response_schema`, enforces `jsonschema.validate`, auto-escalates with error hints on validation failure, and renders syntax-highlighted JSON in the UI.
- **Export & Shareable Trace URLs (`backend/main.py`, `frontend/src/app/page.tsx`):** Persists full `InferResponse` payloads in SQLite (`GET /api/traces/{trace_id}`), supporting `"Copy JSON"`, `"Download Markdown"`, `"Share"` (`?trace=<id>`), and automatic deep-link replay on page load.

### 3.4 Security, Health & Deployment (`backend/main.py`, `render.yaml`)
- **Honest Health Check (`GET /api/health`):** Reports `"live"`, `"degraded"` (key configured and last live call failed), or `"simulated"`, with `last_live_success_at`, `last_live_error`, `live_calls`, `live_failures`, and optional `?probe=true`.
- **Security Controls:** `CORSMiddleware` configured via `CORS_ORIGINS` (`allow_credentials=False`), `slowapi` rate limiting honoring `X-Forwarded-For` (`INFER_RATE` on `/api/infer`, `2/minute` on `/api/benchmark`), optional `X-Admin-Key` (`ADMIN_API_KEY`) on `/api/policy/reset`, `DELETE /api/cache`, and live `/api/benchmark`, plus `LLM_TIMEOUT_S` (`20.0s`) on Gemini HTTP calls.
- **Render Blueprint:** `render.yaml` deploys `backend/` with a persistent disk at `/var/data` (`DB_PATH=/var/data/neuroroute.db`).

---

## 4. Verification Summary

- **Backend Tests:** `FORCE_SIMULATION=1 python -m pytest -q` passes all 48 tests covering pricing/JSON loading, SQLite init & absolute/relative `DB_PATH`, simulation fallback, `self_consistency`/`self_rating`, semantic caching, learned router, budget caps, measured A/B benchmarks, multi-provider failover, SSE streaming, user feedback loop, multi-turn session memory, structured JSON schema validation/escalation, live RAG document upload, trace lookup (`404` & replay), rate limiting (`429`), and admin auth (`401`).
- **Frontend Build:** `npm ci && npx next build` in `frontend/` compiles and typechecks cleanly with zero errors.
