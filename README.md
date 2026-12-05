# NeuroRoute — Self-Optimizing AI Inference Architecture

> **SpectoV National Hackathon (SNH'26) · Challenge SNH-AI-02**  
> Self-contained, adaptive LLM routing, confidence-gated escalation, and cost/latency observability.

NeuroRoute replaces fixed single-path AI inference (`Input → Heavy Model → Output`) with a dynamic computational pathway per query:

```text
Input → Complexity & Risk Estimator → Pathway / Tools → Confidence Check (< 0.75?) → Escalation / Verifier → Output
```

---

## Core Architecture

### 1. Complexity & Risk Estimator (`backend/estimator.py`, `backend/learned_router.py`)
Scores each query on complexity (`0.0–1.0`) and risk (`low | medium | high`), applies the user's `budget_preference` (`0.0` Cost-Saver to `1.0` Max-Accuracy), optionally consults the learned multinomial `LogisticRegression` router (`POST /api/router/train`, `GET /api/router/status`), and selects one of three execution pathways:
- **Fast Path (`fast`)**: Lightweight model (`Gemini 2.5 Flash-Lite`) for simple factual/formatting queries.
- **Moderate Path (`moderate`)**: Local keyword/TF-IDF RAG retrieval over `backend/data/docs/` (supporting `.md` and `.txt` with live upload via `POST /api/docs/upload` and `GET /api/docs`) + medium model (`Gemini 2.5 Flash`).
- **High-Risk Path (`high_risk`)**: Reasoning model (`Gemini 2.5 Pro`) + AST-sandboxed Python evaluator (`backend/sandbox.py`) + secondary **Verifier** pass for financial/math/compliance queries.

### 2. Confidence Check, Hallucination Gate & Automatic Escalation (`backend/router.py`)
Every executed path produces a calibrated `confidence` score (`0.0–1.0`). When `hallucination_check=true`, a self-consistency check compares parallel samples and surfaces disagreements. If `confidence < 0.75` (or JSON schema validation fails), NeuroRoute **automatically escalates** to the next stronger tier (`fast → moderate → high_risk`, capped at **2 hops**) unless capped by per-request `max_cost_usd` / `max_latency_ms` budgets.

### 3. Caching, Multi-Provider Failover & Streaming
- **Exact + Semantic Caching (`backend/database.py`)**: Normalizes repeat queries and matches paraphrases via cosine similarity (`text-embedding-004` live / 256-d signed hash offline, `SEMANTIC_CACHE_MIN_SIM=0.92`) with numeric and schema/history guards.
- **Multi-Provider Registry (`backend/providers/`, `backend/data/models.json`)**: Tracks per-model error rate and p95 latency in SQLite and fails over across Gemini, OpenAI-compatible (Ollama/vLLM), and deterministic simulation providers.
- **SSE Streaming (`POST /api/infer/stream`)**: Streams `step`, `token`, and `result` events in real time to the dashboard.
- **Multi-Turn Memory, Structured Output & Feedback**: Persists `session_id` conversation turns (`session_messages`), enforces optional `response_schema` JSON Schema validation, and adapts category thresholds on user feedback (`POST /api/feedback`).

### 4. Benchmark Methodology (`backend/benchmark.py`)
`POST /api/benchmark` runs a **19-query mixed suite** in either `mode="modeled"` (against `backend/data/pricing.json` baseline constants) or `mode="measured"` (executing a real forced `high_risk` pipeline per case and reporting `answer_agreement_pct`).

### 5. Telemetry, Export & Single-Page Dashboard (`backend/database.py`, `frontend/`)
- Every `POST /api/infer` and `POST /api/infer/stream` call persists full traces to local SQLite (`backend/data/neuroroute.db`) and can be replayed via `GET /api/traces/{trace_id}` or `?trace=<id>` deep links.
- `GET /api/telemetry` returns aggregate KPIs (`total_requests`, `avg_latency_ms`, `cost_saved_pct`, `latency_saved_pct`, `escalation_rate`, `route_breakdown`) and the 25 most recent traces.
- The Next.js App Router dashboard (`frontend/src/app/page.tsx`) renders the live pathway graph, clickable step inspector, session thread (`New chat`), JSON schema drawer, Knowledge Base uploader, `"Copy JSON"` / `"Download Markdown"` / `"Share"` export controls, and Tailwind comparison bars.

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

**Playwright UI Smoke Test:**
Start the backend with `FORCE_SIMULATION=1` and the frontend with `npm run start` (after `npm run build`), then run:
```bash
node frontend/e2e/smoke.mjs
```
Screenshots are saved to `frontend/e2e/screenshots/`.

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
| `SEMANTIC_CACHE_MIN_SIM` | `0.92` | Minimum cosine similarity for semantic cache hits |
| `MODEL_FAST` | `gemini-2.5-flash-lite` | Model ID for the Fast Path |
| `MODEL_MODERATE` | `gemini-2.5-flash` | Model ID for the Moderate Path |
| `MODEL_COMPLEX` | `gemini-2.5-pro` | Model ID for the High-Risk Path |
| `MODEL_VERIFIER` | `gemini-2.5-flash` | Model ID for the secondary Verifier |
| `ROUTER_RETRAIN_EVERY` | `100` | Non-cache trace interval for automatic learned router retraining |
| `OPENAI_BASE_URL` | `""` | Optional OpenAI-compatible failover base URL (Ollama/vLLM) |
| `OPENAI_API_KEY` | `""` | Optional API key for OpenAI-compatible failover provider |
| `ADMIN_API_KEY` | `""` | Optional `X-Admin-Key` protecting `/api/policy/reset`, `DELETE /api/cache`, `/api/router/train`, and live `/api/benchmark` |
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

---

## Demo day

Pre-judging checklist:

- [ ] Open the live site 5 minutes before judging to wake Render (or keep it warm with an uptime pinger).
- [ ] The header pill shows `OK · live`.
- [ ] `"Who wrote Hamlet?"` returns a real answer, with no simulation banner.
- [ ] Click **Reset Policy**, then **Run Benchmark**: 100% accuracy.
- [ ] Run the 4 presets once each so telemetry has data.
- [ ] Do a hard refresh in a private window to check the cold-load experience.
