# WORKFLOW.md — NeuroRoute Implementation Plan (5 Milestones)

This document defines the exact folder structure, API contracts, sequential build milestones, and verification steps for **NeuroRoute (SNH-AI-02)**.

---

## 1. Exact Target Folder Structure

```text
neuroroute/
├── AGENTS.md                         # Project rules, invariants, and conventions
├── WORKFLOW.md                       # 5-milestone build blueprint (this file)
├── README.md                         # Quickstart, architecture overview, and demo guide
├── scripts/
│   └── dev.ps1                       # One-command local launcher (FastAPI + Next.js)
├── backend/
│   ├── .env.example                  # GEMINI_API_KEY=, FORCE_SIMULATION=false, DB_PATH=
│   ├── requirements.txt              # fastapi, uvicorn, pydantic, pydantic-settings, google-genai, pytest, httpx
│   ├── data/
│   │   ├── knowledge_docs/           # Local Markdown/text RAG corpus (4-6 curated docs)
│   │   │   ├── neuroroute_architecture.md
│   │   │   ├── model_pricing_sla.md
│   │   │   ├── ai_governance_compliance.md
│   │   │   └── enterprise_incident_runbook.md
│   │   ├── presets.json              # Curated Easy / Medium / High-Risk / Escalation demo prompts
│   │   └── neuroroute.db             # Auto-created SQLite database (gitignored)
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py                   # FastAPI app, CORS, lifespan DB init, router mounting
│   │   ├── core/
│   │   │   ├── config.py             # Settings via pydantic-settings (.env loading)
│   │   │   └── pricing.py            # Per-tier latency targets, token pricing, Fixed Heavy baseline constants
│   │   ├── models/
│   │   │   └── schemas.py            # All Pydantic request/response, graph, telemetry & benchmark schemas
│   │   ├── storage/
│   │   │   ├── db.py                 # SQLite connection & table migrations (traces, benchmark_runs)
│   │   │   └── repository.py         # CRUD + aggregate KPI queries for traces & benchmarks
│   │   ├── services/
│   │   │   ├── llm_client.py         # Gemini API wrapper (google-genai) + seamless simulation fallback
│   │   │   └── rag_service.py        # Local TF-IDF / token-overlap chunker & retriever over knowledge_docs/
│   │   └── engine/
│   │       ├── estimator.py          # Complexity & risk scorer + budget allocator
│   │       ├── graph_builder.py      # Dynamic DAG generator for fast / moderate / complex pathways
│   │       ├── tools/
│   │       │   └── python_eval.py    # Sandboxed AST-validated Python math/logic evaluator
│   │       ├── paths.py              # Execution handlers for Fast, Moderate, and Complex (+ Verifier) paths
│   │       ├── orchestrator.py       # Pipeline runner, confidence check (< 0.75), escalation & NDJSON streaming
│   │       └── benchmark.py          # Fixed Heavy vs. NeuroRoute benchmark runner & savings calculator
│   │   └── api/
│   │       └── routes.py             # /api/health, /api/presets, /api/infer, /api/infer/stream, /api/telemetry, /api/benchmark
│   └── tests/
│       ├── test_core_and_llm.py      # Milestone 1 tests
│       ├── test_routing_escalation.py# Milestone 2 tests
│       └── test_telemetry_benchmark.py # Milestone 3 tests
└── frontend/
    ├── package.json
    ├── next.config.ts
    ├── tsconfig.json
    ├── postcss.config.mjs
    ├── .env.local.example            # NEXT_PUBLIC_API_URL=http://localhost:8000
    └── src/
        ├── app/
        │   ├── layout.tsx
        │   ├── page.tsx              # Single-page NeuroRoute Demo Dashboard
        │   └── globals.css
        ├── types/
        │   └── neuroroute.ts         # TypeScript mirrors of backend Pydantic schemas
        ├── lib/
        │   └── api.ts                # Fetch helpers + NDJSON streaming consumer for /api/infer/stream
        └── components/
            ├── HeaderBar.tsx         # Brand header, Live/Simulated status badge, Reset Demo button
            ├── QueryControlPanel.tsx # Prompt input, 4 Preset buttons, Budget/Accuracy slider
            ├── PathwayGraph.tsx      # Interactive SVG/node graph lighting up step-by-step + escalation edges
            ├── ExecutionInspector.tsx# Final answer, confidence meter, escalation log, RAG chunks / tool output
            ├── TelemetryCharts.tsx   # KPI cards + Fixed vs. NeuroRoute latency/cost bar charts
            ├── BenchmarkModalOrSection.tsx # One-click Benchmark Suite runner & comparison results
            └── RecentTracesTable.tsx # Clickable history of recent routed queries
```

---

## 2. Core API Contracts & Schemas

### `POST /api/infer` & `POST /api/infer/stream`
**Request (`InferRequest`)**:
```json
{
  "query": "Calculate the compound annual growth rate if revenue grows from $1.2M to $3.1M over 4 years, and verify the math.",
  "budget_accuracy_balance": 0.5,
  "force_simulation": false,
  "preset_id": null
}
```
- `budget_accuracy_balance`: `float` (`0.0` = max cost/latency savings, `0.5` = balanced, `1.0` = max accuracy / stricter confidence).
- Effective escalation threshold: `base 0.75` (can shift slightly with slider, e.g. `0.68` at `0.0` up to `0.85` at `1.0`, while keeping default `0.5 -> 0.75`).

**Response (`InferenceResponse`)**:
```json
{
  "trace_id": "uuid",
  "query": "...",
  "execution_mode": "live | simulated",
  "fallback_reason": null,
  "estimation": {
    "complexity_score": 0.84,
    "risk_level": "high",
    "allocated_budget_tier": "complex",
    "reasoning": "Multi-step financial math requiring verification",
    "signals": ["numeric_computation", "verification_requested"]
  },
  "initial_tier": "complex",
  "final_tier": "complex",
  "escalated": false,
  "escalations": [
    {
      "from_tier": "fast",
      "to_tier": "moderate",
      "initial_confidence": 0.58,
      "threshold": 0.75,
      "reason": "Confidence 0.58 < 0.75; escalating to RAG + medium model"
    }
  ],
  "nodes_executed": [
    {
      "id": "estimator",
      "label": "Complexity Estimator",
      "tier": "system",
      "status": "completed",
      "latency_ms": 8.4,
      "tokens": 0,
      "cost_usd": 0.0,
      "detail": "complexity=0.84, risk=high"
    }
  ],
  "answer": "...",
  "confidence": 0.94,
  "artifacts": {
    "rag_chunks": [{ "doc_id": "...", "title": "...", "score": 0.82, "snippet": "..." }],
    "tool_executions": [{ "tool": "python_eval", "code": "...", "output": "...", "success": true }],
    "verifier_verdict": { "passed": true, "notes": "..." }
  },
  "metrics": {
    "total_latency_ms": 1420.5,
    "prompt_tokens": 640,
    "completion_tokens": 310,
    "total_tokens": 950,
    "estimated_cost_usd": 0.00215,
    "fixed_heavy_baseline_latency_ms": 1850.0,
    "fixed_heavy_baseline_cost_usd": 0.0048,
    "latency_saved_ms": 429.5,
    "latency_saved_pct": 23.2,
    "cost_saved_usd": 0.00265,
    "cost_saved_pct": 55.2
  },
  "created_at": "2026-12-01T11:34:06Z"
}
```

**Streaming Events (`POST /api/infer/stream`, `application/x-ndjson`)**:
Each line is a JSON object:
- `{"type": "node_started", "node_id": "estimator", "label": "...", "tier": "..."}`
- `{"type": "node_completed", "node": { ...ExecutionNode... }}`
- `{"type": "escalation_triggered", "event": { ...EscalationEvent... }}`
- `{"type": "final_result", "result": { ...InferenceResponse... }}`

### Supporting Endpoints
- `GET /api/health` -> `{"status": "ok", "gemini_configured": bool, "default_mode": "live" | "simulated", "db_ready": true, "knowledge_docs_count": int}`
- `GET /api/presets` -> List of 4+ curated presets (`easy`, `medium`, `high_risk`, `escalation`) with expected tier, description, and prompt.
- `GET /api/telemetry?limit=25` -> Aggregate KPIs (total queries, avg latency, Fixed vs. NeuroRoute latency/cost savings %, tier breakdown, escalation rate) + recent traces.
- `DELETE /api/telemetry` -> Clears traces (or resets to seed state via `?reseed=true`) for clean demo resets.
- `POST /api/benchmark` -> Runs a representative 8–12 query suite through **Fixed Heavy Pipeline** vs. **NeuroRoute**, persists summary to `benchmark_runs`, and returns per-query + aggregate comparison metrics.

---

## 3. Sequential Build Milestones

### Milestone 1: Backend Core
**Goal:** Stand up the FastAPI service, configuration, SQLite schema, local knowledge docs, and Gemini/Simulation dual-mode LLM client.
- **Tasks:**
  1. Create `backend/requirements.txt`, `backend/.env.example`, and `backend/app/core/config.py` + `pricing.py`.
  2. Create `backend/app/models/schemas.py` with full Pydantic v2 contracts.
  3. Create `backend/app/storage/db.py` & `repository.py` initializing SQLite tables (`traces`, `benchmark_runs`).
  4. Create `backend/app/services/llm_client.py` supporting `google-genai` live calls and realistic automatic fallback simulation mode (never crashing if `GEMINI_API_KEY` is missing or errors).
  5. Add initial Markdown files in `backend/data/knowledge_docs/` and wire `GET /api/health` in `backend/app/main.py` & `routes.py`.
- **Verification Steps:**
  1. Create venv & install `backend/requirements.txt`.
  2. Run `pytest backend/tests/test_core_and_llm.py` verifying DB initialization, pricing math, and LLM client fallback when no API key is set.
  3. Start `uvicorn app.main:app --port 8000` and run `curl http://localhost:8000/api/health` -> expect HTTP 200 with `"status": "ok"` and `"db_ready": true`.

### Milestone 2: Routing & Escalation Engine
**Goal:** Implement the complete adaptive inference pipeline with 3 distinct paths, confidence estimation, automatic escalation, and NDJSON streaming.
- **Tasks:**
  1. Implement `backend/app/engine/estimator.py` (complexity/risk heuristics + optional fast LLM/rule fusion + `budget_accuracy_balance` allocation).
  2. Implement `backend/app/services/rag_service.py` (document chunking + TF-IDF/BM25-style local retrieval over `knowledge_docs/`).
  3. Implement `backend/app/engine/tools/python_eval.py` (AST-sandboxed math/code evaluator with timeout).
  4. Implement `backend/app/engine/graph_builder.py` and `paths.py` for:
     - **Fast Path** (`~120ms` target)
     - **Moderate Path** (Local RAG + Medium model)
     - **Complex Path** (Multi-step reasoning + Python evaluator + Secondary Verifier model)
  5. Implement `backend/app/engine/orchestrator.py` enforcing confidence check (`< 0.75` default), automatic escalation (`fast -> moderate -> complex`), escalation logging, and event callbacks for both `POST /api/infer` and `POST /api/infer/stream`.
- **Verification Steps:**
  1. Run `pytest backend/tests/test_routing_escalation.py` covering:
     - Easy query -> routes to `fast`, ~120ms in sim mode, zero escalations.
     - Medium knowledge query -> routes to `moderate`, returns `rag_chunks`.
     - High-risk/math query -> routes to `complex`, executes `python_eval` + `verifier_verdict`.
     - Ambiguous/tricky low-confidence query -> starts on `fast`, returns confidence `< 0.75`, automatically escalates and logs `EscalationEvent`.
     - Security test on `python_eval` rejecting `__import__('os').system(...)`.
  2. Smoke test `POST /api/infer` and `POST /api/infer/stream` with `curl` verifying streamed NDJSON node events.

### Milestone 3: Benchmark & Telemetry
**Goal:** Persist every trace, calculate Fixed Heavy vs. NeuroRoute savings, and implement Benchmark Mode.
- **Tasks:**
  1. Wire `orchestrator.py` to persist every completed inference trace into SQLite via `repository.py`.
  2. Implement `GET /api/telemetry` and `DELETE /api/telemetry` returning aggregate KPIs, tier distribution, escalation rate, and recent traces.
  3. Implement `backend/app/engine/benchmark.py` and `POST /api/benchmark` running a balanced workload (Easy, Medium, High-Risk, Escalation cases) through **Fixed Heavy Pipeline** vs. **NeuroRoute**, computing exact latency saved (ms & %), token reduction %, and cost saved ($ & %).
- **Verification Steps:**
  1. Run `pytest backend/tests/test_telemetry_benchmark.py` verifying trace persistence, KPI aggregation, and benchmark comparison proving measurable latency & cost savings (>35% cost/latency savings on mixed workload).
  2. Run `curl -X POST http://localhost:8000/api/benchmark` and `curl http://localhost:8000/api/telemetry` and confirm valid JSON payloads.

### Milestone 4: Frontend Visual Graph & Dashboard
**Goal:** Build the single-page Next.js + Tailwind CSS visual dashboard with live step-by-step graph animation, controls, and charts.
- **Tasks:**
  1. Scaffold `frontend/` with Next.js (App Router, TypeScript, Tailwind CSS), `lucide-react`, and `recharts`.
  2. Create `frontend/src/types/neuroroute.ts` and `frontend/src/lib/api.ts` (including NDJSON stream reader).
  3. Build `HeaderBar.tsx` (status badge for `LIVE GEMINI` vs `SIMULATION MODE`, reset button) and `QueryControlPanel.tsx` (prompt input, Easy / Medium / High-Risk / Escalation preset buttons, Budget ↔ Accuracy slider).
  4. Build `PathwayGraph.tsx` rendering the live DAG (`Input -> Estimator -> [Fast | Moderate (RAG + Medium) | Complex (Reasoner + Python Tool + Verifier)] -> Confidence Check -> [Escalation Edge] -> Output`) that lights up step-by-step as stream events arrive.
  5. Build `ExecutionInspector.tsx`, `TelemetryCharts.tsx` (Fixed vs. NeuroRoute savings bar/comparison charts + KPIs), `BenchmarkModalOrSection.tsx`, and `RecentTracesTable.tsx`.
- **Verification Steps:**
  1. Run `npm run build` and `npx tsc --noEmit` in `frontend/` -> zero errors.
  2. Start both backend (`:8000`) and frontend (`:3000`), open in browser, trigger presets, adjust the Budget/Accuracy slider, run Benchmark Mode, and verify live graph animations, escalation banner, and charts update cleanly without console errors.

### Milestone 5: Demo Polish & Seed Data
**Goal:** Prepare hackathon-ready demo presets, knowledge corpus, pre-seeded telemetry, launcher script, and full end-to-end verification.
- **Tasks:**
  1. Populate `backend/data/presets.json` with polished Easy, Medium, High-Risk, and Escalation showcase prompts + `GET /api/presets`.
  2. Enrich `backend/data/knowledge_docs/` and add an optional startup seed loader (seeds 8–10 realistic traces if `traces` table is empty, plus Reset/Reseed button in UI).
  3. Write `README.md` (architecture diagram, setup, `.env` instructions, demo script for judges) and `scripts/dev.ps1` to launch backend + frontend cleanly.
  4. Polish UI visual hierarchy, loading/empty states, responsiveness, and error handling.
- **Verification Steps:**
  1. Run full backend test suite (`pytest`).
  2. Run frontend production check (`npm run build`).
  3. Execute full end-to-end browser walkthrough across all 4 presets (Easy, Medium, High-Risk, Escalation), slider extremes (`0.0` vs `1.0`), and Benchmark Mode, verifying zero runtime errors.
