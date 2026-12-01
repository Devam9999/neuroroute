# AGENTS.md — NeuroRoute Project Rules & Conventions

> **Hackathon:** SpectoV National Hackathon (SNH'26) — Challenge **SNH-AI-02**  
> **Project:** NeuroRoute: Self-Optimizing AI Inference Architecture  
> **Mode:** Solo Hackathon MVP (self-contained, zero external DB/Docker dependencies)

---

## 1. Mission & Core Architecture

NeuroRoute replaces fixed single-path AI inference (`Input -> Model -> Output`) with a dynamic, self-optimizing computational pathway per query:

```text
Input -> Complexity Estimator -> Model/Tool Graph Generation -> Execution -> Confidence Check -> Escalation / Termination
```

Every implementation must uphold these 5 core capabilities:
1. **Complexity & Risk Estimator**: Scores incoming queries on complexity (`0.0–1.0`) and risk (`low | medium | high`), factors in the user's `budget_accuracy_balance` (`0.0–1.0`), and allocates a computational budget.
2. **Dynamic Routing (3 Distinct Pathways)**:
   - **Fast Path** (`fast`): Lightweight/fast model for simple queries (~120 ms target in live/simulated fast path).
   - **Moderate Path** (`moderate`): Local RAG retrieval over `backend/data/knowledge_docs/` + medium model.
   - **High-Risk / Complex Path** (`complex`): Multi-step reasoning + sandboxed external tool execution (Python math/code evaluator) + secondary Verifier model pass.
3. **Confidence Estimation & Automatic Escalation**:
   - Every executed path produces a calibrated `confidence` score (`0.0–1.0`).
   - If confidence falls below the escalation threshold (default `0.75`), the orchestrator **automatically escalates** to the next stronger tier (`fast -> moderate -> complex`, or `fast -> complex` on high risk), records an `EscalationEvent`, and executes the upgraded graph.
   - Cap escalations at **max 2 hops** per request to guarantee termination.
4. **Telemetry & Benchmark Comparison**:
   - Track `latency_ms`, `prompt_tokens`, `completion_tokens`, `total_tokens`, `estimated_cost_usd`, `nodes_executed`, `confidence`, and `escalations` for every request.
   - Compare every request and benchmark suite run against a **Fixed Heavy Pipeline** baseline (always running Complex + Verifier) to prove measurable latency and cost savings.
5. **Visual Demo Dashboard**:
   - Single-page Next.js UI where users/judges can type queries or trigger presets (**Easy**, **Medium**, **High-Risk**, **Escalation**), watch the pathway graph light up step-by-step in real time, adjust a **Budget ↔ Accuracy** slider, and inspect Fixed vs. NeuroRoute savings charts.

---

## 2. Tech Stack & Constraints

- **Backend**: Python 3.11+, FastAPI, Pydantic v2, Uvicorn, standard library `sqlite3` (or `aiosqlite`).
- **Frontend**: Next.js (App Router, TypeScript), Tailwind CSS, `lucide-react` for icons, `recharts` (or lightweight SVG) for charts.
- **Storage**: Local SQLite (`backend/data/neuroroute.db`) + local JSON/Markdown files (`backend/data/`). **No Docker, Postgres, Redis, or external vector databases.**
- **Dual LLM Mode (Never-Crash Guarantee)**:
  - Read `GEMINI_API_KEY` from `backend/.env` (optional).
  - Use the official `google-genai` SDK when `GEMINI_API_KEY` is present and `FORCE_SIMULATION` is `false`.
  - **Automatic Fallback**: If `GEMINI_API_KEY` is missing, invalid, rate-limited (`429`), or network-unreachable, seamlessly fall back to the deterministic/realistic **Simulation Engine** (`execution_mode: "simulated"`).
  - Always expose `execution_mode: "live" | "simulated"` in API responses and UI badges so judges know which mode ran.

---

## 3. Repository & Code Conventions

### Directory Boundaries
- Keep all backend logic under `backend/app/` (`api/`, `core/`, `engine/`, `models/`, `services/`, `storage/`).
- Keep all sample knowledge documents, presets, and SQLite DB under `backend/data/`.
- Keep all frontend source under `frontend/src/` (`app/`, `components/`, `lib/`, `types/`).

### Backend Rules
- **Typed Schemas First**: All API payloads and internal pipeline state use Pydantic v2 models in `backend/app/models/schemas.py`. Mirror these exact contracts in `frontend/src/types/neuroroute.ts`.
- **Streaming + Sync Parity**: Support both `POST /api/infer` (returns complete `InferenceResponse` JSON) and `POST /api/infer/stream` (streams NDJSON/SSE `StreamEvent` objects as each node starts/completes/escalates, ending with the final `InferenceResponse`).
- **Safe Tool Sandbox**: The Complex Path Python math/code evaluator (`backend/app/engine/tools/python_eval.py`) MUST restrict execution using an AST safety check + restricted builtins (`math`, `statistics`, basic arithmetic/collections only — NO file I/O, `os`, `sys`, `subprocess`, `socket`, or arbitrary imports) and a strict timeout (<= 2s).
- **Deterministic Pricing Table**: Store token pricing and baseline model cost constants in one central module (`backend/app/core/pricing.py`) so live mode, simulation mode, and Fixed Heavy baseline calculations are 100% consistent.
- **Zero Unhandled Exceptions in Demo Paths**: API routes must return structured JSON errors (`4xx`/`5xx`) for invalid inputs, and LLM/network errors must fall back to simulation mode with a clear `fallback_reason` field rather than crashing.

### Frontend Rules
- **Single-Page Experience**: Keep the entire demo accessible on `/` without multi-page navigation friction.
- **Responsive & Judge-Friendly**: Dark/high-contrast AI observability aesthetic, clear visual distinction between active, completed, skipped, and escalated graph nodes.
- **No Hardcoded Backend URLs**: Read `NEXT_PUBLIC_API_URL` (default `http://localhost:8000`) from `frontend/src/lib/api.ts`.
- **Clean TypeScript**: Must pass `npm run build` and `tsc --noEmit` with zero errors.

---

## 4. Verification Discipline for Future Agents

Before marking any milestone complete:
1. Never leave placeholder `TODO` stubs in completed milestone modules.
2. Run backend tests (`pytest` from `backend/`) and live HTTP smoke checks (`curl` or `Invoke-RestMethod`) after backend changes.
3. Run frontend typecheck/build (`npm run build`) after frontend changes.
4. Preserve existing docstrings, comments, and `AGENTS.md` / `WORKFLOW.md` invariants unless explicitly asked to revise them.
