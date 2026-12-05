# NeuroRoute — Self-Optimizing AI Inference Architecture

> **SpectoV National Hackathon (SNH'26) · Challenge SNH-AI-02**  
> Self-contained, adaptive LLM routing, confidence-gated escalation, and cost/latency observability.

NeuroRoute replaces fixed single-path AI inference (`Input → Heavy Model → Output`) with a dynamic computational pathway per query:

```text
Input → Complexity & Risk Estimator → Pathway / Tools → Confidence Check (< 0.75?) → Escalation / Verifier → Output
```

---

## Core Architecture

### 1. Complexity & Risk Estimator (`backend/estimator.py`)
Scores each query on complexity (`0.0–1.0`) and risk (`low | medium | high`), applies the user's `budget_preference` (`0.0` Cost-Saver to `1.0` Max-Accuracy), and selects one of three execution pathways:
- **Fast Path (`fast`)**: Lightweight model (`Gemini 2.5 Flash-Lite`) for simple factual/formatting queries.
- **Moderate Path (`moderate`)**: Local keyword/TF-IDF RAG retrieval over `backend/data/docs/` + medium model (`Gemini 2.5 Flash`) for policy and runbook questions.
- **High-Risk Path (`high_risk`)**: Reasoning model (`Gemini 2.5 Pro`) + AST-sandboxed Python evaluator (`backend/sandbox.py`) + secondary **Verifier** pass for financial/math/compliance queries.

### 2. Confidence Check & Automatic Escalation (`backend/router.py`)
Every executed path produces a calibrated `confidence` score (`0.0–1.0`). If `confidence < 0.75`, NeuroRoute **automatically escalates** to the next stronger tier (`fast → moderate → high_risk`, capped at **2 hops** to guarantee termination) and records an explicit escalation step in the trace.

### 3. Benchmark Methodology (`backend/benchmark.py`)
`POST /api/benchmark` runs a **15-query mixed suite** (5 easy, 4 RAG/policy, 4 math/high-risk, 2 ambiguity/escalation cases) and compares NeuroRoute against a **Fixed Heavy Pipeline** baseline (always running `complex + verifier`), measuring per-query and aggregate latency and USD cost savings using a single deterministic pricing table (`backend/pricing.py`).

### 4. Telemetry & Single-Page Dashboard (`backend/database.py`, `frontend/`)
- Every `POST /api/infer` call persists to local SQLite (`backend/data/neuroroute.db`).
- `GET /api/telemetry` returns aggregate KPIs (`total_requests`, `avg_latency_ms`, `cost_saved_pct`, `latency_saved_pct`, `escalation_rate`, `route_breakdown`) and the 25 most recent traces.
- The Next.js App Router dashboard (`frontend/src/app/page.tsx`) renders the live 6-node pathway graph, clickable step inspector, presets, budget slider, and Tailwind comparison bars with zero external chart/animation dependencies.

---

## Local Setup

### One-Command Launcher (Windows PowerShell)
```powershell
.\scripts\dev.ps1
```
Starts FastAPI at `http://127.0.0.1:8000` and Next.js at `http://localhost:3000`.

### Manual Setup
**Backend:**
```powershell
cd backend
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8000
```
*(Optional: copy `backend/.env.example` to `backend/.env` and set `GEMINI_API_KEY` for live Gemini mode. Without a key—or on rate-limit/network errors—NeuroRoute automatically falls back to deterministic simulation mode.)*

**Frontend:**
```powershell
cd frontend
npm install
npm run dev
```

**Tests & Build:**
```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests -v
cd frontend && npm run build
```

---

## Deployment & Live URLs

- **Frontend (Vercel):** Set `NEXT_PUBLIC_API_URL` to your deployed backend URL (e.g., `https://neuroroute-backend.onrender.com`).
- **Backend (Render):** Deployed via [`render.yaml`](render.yaml) with persistent SQLite disk at `/var/data/neuroroute.db` and `/api/health` health check.

---

## Environment Variables

| Variable | Default | Description |
| :--- | :--- | :--- |
| `GEMINI_API_KEY` | `""` | Google Gemini API key (falls back to deterministic simulation if unset or failing) |
| `FORCE_SIMULATION` | `false` | Force deterministic simulation mode even when `GEMINI_API_KEY` is set |
| `DB_PATH` | `data/neuroroute.db` | SQLite path (relative to `backend/` or absolute path like `/var/data/neuroroute.db`) |
| `DOCS_DIR` | `data/docs` | Local Markdown RAG corpus directory |
| `CONFIDENCE_THRESHOLD` | `0.75` | Default confidence gate threshold |
| `CONFIDENCE_METHOD` | `self_consistency` | Live confidence method: `self_consistency`, `self_rating`, or `heuristic` |
| `RAG_ROUTE_MIN_SCORE` | `0.30` | Minimum RAG pre-check score to promote `fast -> moderate` |
| `POLICY_WINDOW` | `20` | Sliding window size for two-way EMA policy adaptation |
| `CACHE_TTL_S` | `86400` | TTL (seconds) for normalized query cache entries |
| `ADMIN_API_KEY` | `""` | Optional `X-Admin-Key` protecting `/api/policy/reset`, `DELETE /api/cache`, and live `/api/benchmark` |
| `INFER_RATE` | `30/minute` | `slowapi` rate limit for `POST /api/infer` |
| `LLM_TIMEOUT_S` | `20.0` | HTTP timeout (seconds) for live Gemini API requests |
| `CORS_ORIGINS` | `http://localhost:3000,http://127.0.0.1:3000` | Comma-separated allowed CORS origins (set to Vercel domain in production) |
| `NEXT_PUBLIC_API_URL` | `http://127.0.0.1:8000` | Frontend base URL for backend API calls |

---

## Key Engineering Trade-Offs
- **Dual Live/Simulated LLM Mode**: Guarantees zero-crash demos even when API keys are absent or rate-limited (`429`), while keeping token pricing and baseline math identical across modes.
- **AST-Restricted Python Sandbox**: Uses Python `ast` allow-listing + restricted `math` builtins with a strict timeout instead of arbitrary `exec()`, preventing file/network/OS access on high-risk math queries.
- **Zero-External-Infra Storage**: Uses stdlib `sqlite3` and local Markdown docs instead of Docker/Postgres/external vector DBs for instant local portability.
- **Zero-Dependency UI Charts**: Built with Tailwind CSS progress bars and `lucide-react` icons rather than heavy charting libraries, keeping the frontend bundle fast and easy to maintain.

---

## Known Limitations
- **Single-Instance Persistence & Rate Limiting:** SQLite (`neuroroute.db`) and `slowapi`'s in-memory limiter are designed for a single backend instance (e.g., Render single web service with persistent disk), not horizontal multi-worker scaling.
- **In-Memory TF-IDF RAG:** Retrieval operates over local `backend/data/docs/*.md` chunks in memory; large corpora would require an external vector index.
- **Modeled Baseline Savings:** Fixed Heavy baseline comparisons use modeled latency/pricing constants from `backend/pricing.py` rather than running a second live heavy call on every request.
