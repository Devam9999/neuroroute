# NeuroRoute — Detailed Engineering & Architecture Report

> **Project:** NeuroRoute: Self-Optimizing AI Inference Architecture  
> **Hackathon / Track:** SpectoV National Hackathon (SNH'26) — Challenge `SNH-AI-02`  
> **Repository:** `neuroroute` (`backend/` + `frontend/` + `scripts/`)

---

## 1. Problem Statement

Traditional AI inference pipelines route every incoming prompt through a **fixed single-path architecture** (`Input -> Heavy Model -> Output`). That design creates two competing failure modes:

1. **Over-provisioning on simple queries:** Trivial factual or formatting prompts (e.g., *"What is the capital of France?"*, *"What is 2 + 2?"*) pay the full token cost and multi-second latency of a flagship reasoning model plus verification.
2. **Under-verification on ambiguous or high-risk queries:** Without a calibrated confidence gate, tool-backed verification, or historical adaptation, uncertain responses are returned unchecked—and repeated escalation patterns waste extra model hops on every future request.

**NeuroRoute's goal** is to replace static inference with a self-contained, self-optimizing computational pathway per query that:
- Routes simple queries to a low-latency fast tier (`fast`),
- Grounds domain/policy queries in local RAG (`moderate`),
- Protects high-risk math/compliance queries with an AST-sandboxed Python evaluator and a secondary Verifier model (`high_risk`),
- Automatically escalates when confidence falls below `0.75` (capped at 2 hops),
- Learns from historical escalation rates per query category to promote future queries directly,
- Caches repeat normalized queries at `$0.00` cost, and
- Quantifies every request and 15-query benchmark run against a **Fixed Heavy Pipeline** baseline (`complex + verifier`).

---

## 2. Project Architecture

### 2.1 End-to-End Execution Pipeline

```text
POST /api/infer
  │
  ▼
[1] Normalized Query Cache (SQLite: query_cache)
  ├── HIT  ──► Return cached response (2.4 ms, 0 tokens, $0.00, cache_hit=true)
  └── MISS
       │
       ▼
[2] Complexity & Risk Estimator (backend/estimator.py)
       │  Scores query (0.0–1.0) using length, domain keywords,
       │  high-risk keywords, math patterns, trivial arithmetic guard,
       │  and user budget_preference (0.0–1.0).
       ▼
[3] Online Policy Engine (backend/policy.py + SQLite: policy_stats)
       │  Classifies query into: simple | rag_policy | math_logic | ambiguous.
       │  If category dynamic_threshold < 0.75, promotes initial route directly
       │  to skip wasted escalation hops.
       ▼
[4] Pathway Execution (backend/router.py + backend/llm_client.py)
  ├── fast       ──► Gemini 2.5 Flash-Lite
  ├── moderate   ──► Local RAG (backend/data/docs/*.md) + Gemini 2.5 Flash
  └── high_risk  ──► Optional RAG + AST Python Sandbox (backend/sandbox.py)
                     + Gemini 2.5 Pro + Secondary Verifier (Gemini 2.5 Flash)
       │
       ▼
[5] Confidence Gate & Auto-Escalation (threshold = 0.75, max 2 hops)
  ├── confidence < 0.75 or ambiguity signal ──► Escalate tier & re-execute
  └── confidence >= 0.75 or high_risk       ──► Terminate
       │
       ▼
[6] Persistence & Baseline Comparison (backend/database.py + backend/pricing.py)
       ├── Update policy_stats (lower threshold by 0.10 if runs >= 3 & esc > 25%)
       ├── Store response in query_cache
       ├── Persist trace in SQLite traces table
       └── Return InferResponse with Fixed Heavy Baseline savings
```

### 2.2 Repository Layout

| Area | Key Files | Responsibility |
| :--- | :--- | :--- |
| **Backend Core** | `backend/main.py`, `backend/config.py`, `backend/schemas.py`, `backend/pricing.py` | FastAPI endpoints, `.env` settings, Pydantic v2 contracts, deterministic token/latency pricing |
| **Routing & Intelligence** | `backend/estimator.py`, `backend/router.py`, `backend/policy.py`, `backend/sandbox.py`, `backend/rag.py`, `backend/llm_client.py` | Complexity scoring, orchestration & cache, online policy learner, AST math sandbox, local RAG, Gemini + simulation fallback |
| **Storage & Benchmark** | `backend/database.py`, `backend/benchmark.py`, `backend/data/docs/*.md`, `backend/data/neuroroute.db` | SQLite persistence (`traces`, `benchmark_runs`, `policy_stats`, `query_cache`), 15-query mixed benchmark suite |
| **Frontend Console** | `frontend/src/app/page.tsx`, `frontend/src/components/PathwayGraph.tsx`, `frontend/src/components/TelemetryCharts.tsx`, `frontend/src/lib/api.ts`, `frontend/src/types/neuroroute.ts` | Next.js App Router single-page AI observability console with SVG pipeline playback, evidence inspector, and policy matrix |
| **Tests & Tooling** | `backend/tests/*.py`, `scripts/dev.ps1`, `README.md`, `AGENTS.md` | Unit/API test suite, one-command PowerShell launcher, project conventions |

---

## 3. What Was Built & How It Works (In Detail)

### 3.1 Trace Persistence, Telemetry & 15-Query Benchmark (`b1cf29b`)
- **SQLite Trace Persistence (`backend/database.py`, `backend/main.py`):**
  - Updated `init_db()` to manage the `traces` table storing `id`, `timestamp`, `query`, `route`, `complexity`, `confidence`, `escalated`, `total_latency_ms`, `total_cost_usd`, `tokens_used`, `cache_hit`, `steps_json`, and `baseline_json` (with automatic schema migration when upgrading from the earlier Ticket 1 table).
  - Wired `save_trace(result)` into `POST /api/infer` so every inference call persists immediately.
- **Aggregate Telemetry (`GET /api/telemetry`):**
  - `get_telemetry()` aggregates all rows in `traces` to compute `total_requests`, `cache_hits`, `avg_latency_ms`, `total_cost_usd`, `baseline_cost_usd`, `cost_saved_pct`, `latency_saved_pct`, `escalation_rate`, `route_breakdown` (`fast`, `moderate`, `high_risk`), `learned_policies`, and the 25 most recent `TraceRecord` entries.
- **15-Query Mixed Benchmark (`backend/benchmark.py`, `POST /api/benchmark`):**
  - Runs `BENCHMARK_SUITE` across 4 categories: **5 easy**, **4 RAG/policy**, **4 math/high-risk**, and **2 escalation** cases (`simulate_delay=False`, `use_cache=False`, `learn_policy=False` so benchmarks measure real execution cleanly without mutating live policy state).
  - Persists aggregate results in `benchmark_runs` via `save_benchmark_run()` and returns per-query plus overall savings metrics.

### 3.2 Trivial Arithmetic Fast-Path Fix & Latency Clarity (`0b65b3c`)
- **Issue:** Short, unambiguous arithmetic like `"What is 2 + 2?"` previously matched `_MATH_PATTERN` (`+0.30`), pushing its score to `0.42` and routing it to `moderate` instead of `fast`.
- **Implementation (`backend/estimator.py`):** Added `_TRIVIAL_ARITHMETIC` (`^\s*(?:what\s+is\s+)?\d{1,4}\s*[\+\-\*\/]\s*\d{1,4}\s*\??\s*$`). When matched with no domain-doc hits, no high-risk keywords, and `budget_preference <= 0.6`, it adds only `+0.08` (`trivial_arithmetic`), keeping `"What is 2 + 2?"` on the `fast` path while keeping complex/compliance math on `high_risk`.
- **UI Clarification (`frontend/src/components/TelemetryCharts.tsx`):** Added an explicit note explaining that individual `high_risk` queries can show negative latency savings (slower than a single heavy pass because they execute AST sandbox + reasoning + verification), and styled negative deltas in amber as `X.X% slower (verified)`.

### 3.3 Online Policy Learner, Normalized Cache, Gemini Support & Benchmark Accuracy (`ba6466c`)
- **Online Self-Optimizing Policy Engine (`backend/policy.py`, `backend/router.py`, `backend/main.py`):**
  - `classify_query_category()` maps each query to `simple`, `rag_policy`, `math_logic`, or `ambiguous`.
  - `record_policy_outcome()` updates `total_runs` and `escalations` in SQLite `policy_stats`. Whenever `total_runs >= 3` and `escalations / total_runs > 0.25` on an escalated run, `dynamic_threshold` is lowered by `0.10` (floored at `0.45`).
  - On subsequent queries in a category whose `dynamic_threshold < 0.75`, `run_inference()` promotes the initial route directly (`fast -> moderate` or `high_risk` for `ambiguous` / threshold `<= 0.55`) without wasting an escalation hop.
  - Added `POST /api/policy/reset` to restore all 4 categories to `total_runs=0`, `escalations=0`, `dynamic_threshold=0.75` for live demos.
- **Normalized Query Cache (`backend/router.py`, `backend/database.py`):**
  - `_cache_key()` normalizes whitespace and casing (`re.sub(r"\s+", " ", query.strip().lower())`) paired with rounded `budget_preference` and `force_simulation`.
  - Cache hits return `cache_hit: true`, `2.4 ms` latency, `0` tokens, `$0.00` cost, and `100.0%` cost savings.
- **Live Gemini Support (`backend/llm_client.py`):**
  - Lazily initializes `google.genai.Client(api_key=settings.gemini_api_key)` when `GEMINI_API_KEY` is configured and `FORCE_SIMULATION` is false, mapping `fast` -> `gemini-2.5-flash-lite`, `moderate` -> `gemini-2.5-flash`, `complex` -> `gemini-2.5-pro`, and `verifier` -> `gemini-2.5-flash`, with automatic fallback to deterministic simulation on any API/quota error.
- **Benchmark Accuracy & AST Regex Upgrade (`backend/benchmark.py`, `backend/sandbox.py`):**
  - Added `_evaluate_accuracy()` checking non-empty answers, expected substrings, expected RAG doc citations, exact AST sandbox numeric results, and escalation gate invariants, reporting `accuracy_pct` (`100.0%` in tests).
  - Updated `_MATH_EXPR_RE` in `backend/sandbox.py` so power operators (`**`) and compound function expressions (`sqrt(144) * 25 + 150`) extract and evaluate cleanly.

### 3.4 AI Systems Observability Console Redesign (`4336a58` + RAG Key Fix)
- **Visual System (`frontend/src/app/globals.css`, `frontend/src/app/layout.tsx`, `frontend/src/app/page.tsx`):**
  - Obsidian/zinc surface hierarchy (`#09090B` canvas, `#111113` cards, `border-zinc-800/90` with subtle top-edge highlight), semantic tier accents (Emerald `fast`/savings, Sky `moderate` RAG, Amber `escalated`, Violet `high_risk`), and `tabular-nums` monospace metrics.
  - Sticky top telemetry header bar showing backend health, active mode (`live` / `simulated`), total requests, and cumulative cost saved %.
- **Interactive SVG Pipeline (`frontend/src/components/PathwayGraph.tsx`):**
  - 6-node horizontal pipeline (`Input` -> `Estimator` -> `Pathway / Tools` -> `Confidence Gate` -> `Escalation / Verifier` -> `Output`) with inline SVG connectors, CSS `.animate-dash-flow` pulse lines, staggered `120 ms` node-by-node playback on each run, and a clickable Execution Inspector.
- **Evidence Panel & Policy Studio (`frontend/src/app/page.tsx`, `frontend/src/components/TelemetryCharts.tsx`):**
  - Side-by-side **Final Answer** and **Evidence & Verification** panel with expandable RAG snippets, Python AST sandbox output, verifier verdict, and `CACHE HIT` badge. (Also fixed React duplicate key warning when multiple RAG chunks come from the same file by keying on `${src.doc_id}-${idx}`.)
  - **Policy Adaptation Matrix** showing each category's `0.45–0.75` threshold bar, run count, escalation rate, **Reset Policy** button, horizontal stacked baseline comparison bars, and filterable recent traces (`All`, `Fast`, `Moderate`, `High-Risk`, `Escalated`).

### 3.5 RAG Corpus, Launcher, Docs & Ponytail Rules (`4cb0cd7`, `ad0e531`)
- Enriched the 5 local Markdown knowledge docs in `backend/data/docs/` (`api_rate_limits.md`, `deployment_checklist.md`, `incident_runbook.md`, `leave_policy.md`, `refund_rules.md`) with concrete operational numbers and edge rules.
- Added `scripts/dev.ps1` to launch FastAPI (`127.0.0.1:8000`) and Next.js (`localhost:3000`) in one command, plus `README.md` and `dietrichgebert/ponytail` minimalist engineering skills/rules (`.agents/skills/ponytail*/`, `AGENTS.md`).

---

## 4. Key Engineering Decisions & Reasons

| Decision | Alternative Considered | Reason Chosen |
| :--- | :--- | :--- |
| **SQLite (`sqlite3`) for traces, cache, policy & benchmarks** | Postgres + Redis + external vector DB (Docker) | Zero external services or containers; instant local startup, deterministic test isolation via `tmp_path`, and full SQL aggregation in stdlib Python. |
| **Deterministic simulation fallback in `LLMClient`** | Hard-failing when `GEMINI_API_KEY` is missing or rate-limited (`429`) | Guarantees zero-crash live demos and offline testability while keeping pricing/latency models identical between `live` and `simulated` modes. |
| **AST allow-listed Python sandbox (`sandbox.py`)** | `eval()`/`exec()` or external subprocess container | Prevents arbitrary file/OS/network execution at the trust boundary using Python's `ast` module and restricted `math`/`statistics` builtins with zero extra dependencies. |
| **Direct route promotion via `policy_stats` (`dynamic_threshold`)** | Static threshold (`0.75`) forever | Eliminates repeated wasted escalation hops once a category proves escalation-prone (`>= 3` runs and `> 25%` escalation rate), while keeping `POST /api/policy/reset` for repeatable demos. |
| **Cache key includes normalized query + `budget_preference` + `force_simulation`** | Caching by raw query string only | Prevents serving stale cached routes when a user moves the Budget ↔ Accuracy slider or switches simulation mode, while still catching whitespace/casing variations. |
| **Benchmark runs with `use_cache=False, learn_policy=False`** | Running benchmark through live cache and policy learner | Ensures the 15-query benchmark measures actual routing, RAG, sandbox, and escalation behavior on every run without skewing live user telemetry or policy stats. |
| **Pure Tailwind CSS + inline SVG (`PathwayGraph`, `TelemetryCharts`)** | `recharts`, `framer-motion`, or graph libraries | Follows Ponytail minimalist rules: zero extra npm bundle weight, full dark obsidian styling control, and zero React 19 peer-dependency conflicts. |
| **Local keyword/overlap RAG over `backend/data/docs/`** | Embedding API calls + vector store | Sub-20 ms deterministic retrieval with zero API latency/cost and predictable doc citations in both live and simulated modes. |

---

## 5. Verification Summary

- **Backend Tests (`backend\tests`):** Verified `11 passed in 11.26s` after the backend changes (`test_core_and_llm.py`, `test_routing_escalation.py`, `test_telemetry_benchmark.py` covering pricing, SQLite init, simulation fallback, `/api/health`, AST sandbox safety, RAG retrieval, budget preference routing, all 4 `/api/infer` scenarios, `/api/telemetry`, 15-query `/api/benchmark` with `100.0%` accuracy, normalized query cache hits, and policy learner adaptation + `/api/policy/reset`).
- **Frontend Build (`frontend/`):** Verified `npm run build` compiled, linted, and typechecked with zero errors (`/` prerendered at `9.13 kB`), followed by a one-line React key fix in `frontend/src/app/page.tsx` (`${src.doc_id}-${idx}`) verified during live `next dev` usage.
