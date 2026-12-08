# NeuroRoute

**Ask any question. NeuroRoute picks the cheapest way to answer it well, and checks itself when it isn't sure.**

> SpectoV National Hackathon (SNH'26) - AI Track - Challenge **SNH-AI-02: Self-Optimizing AI Inference Architecture**

| | |
| :--- | :--- |
| **Live app** | https://neuroroute-virid.vercel.app |
| **Backend API** | https://neuroroute-8u3o.onrender.com (health: `/api/health`, API docs: `/docs`) |
| **Built by** | Solo participant: _your name_ |
| **Demo video** | _add link (2-3 min)_ |

> The backend runs on Render's free tier and sleeps when idle. The first question after a pause can take 30-60 seconds while it wakes up. After that, answers are fast.

![NeuroRoute dashboard](docs/screenshots/dashboard.png)

---

## The problem

Most AI apps send every question to one big model:

```text
Question -> Big expensive model -> Answer
```

So "What is the capital of France?" costs as much and takes as long as a tricky refund dispute. Meanwhile, the risky questions get **no extra checking**: the same single pass, returned as if it were certain.

## What NeuroRoute does

It treats each question differently:

```text
Question -> How hard / how risky? -> Pick a route -> Answer -> Sure enough? --no--> Try a stronger route
                                                                  | yes
                                                                  v
                                                     (risky?) Second check -> Answer
```

| Route (UI name) | Used for | What it does |
| :--- | :--- | :--- |
| **Quick answer** (`fast`) | Simple facts, small arithmetic | Small, fast model. No extra steps. |
| **Look it up** (`moderate`) | Questions about company rules | Searches the company documents first, then answers **only** from them and cites the file. |
| **Careful analysis** (`high_risk`) | Money, legal, or conflicting conditions | Calculator for exact numbers, stronger reasoning, then a **second check** by a separate model call. |

If an answer's confidence is below **75%**, NeuroRoute **passes it up** to the next route automatically (at most 2 hops, so it always finishes).

---

## Try it in 2 minutes (for judges)

1. Open the live app (wait for the first load if the backend is waking up).
2. Click the four example buttons in order and watch the route change:

| Example | What you should see |
| :--- | :--- |
| **A simple fact**: "What is the capital of France?" | Quick answer, about a second, a fraction of the big-model cost. |
| **A company-rule question**: leave carry-over | Look it up, cites `leave_policy.md`. |
| **Money math**: ₹10,000 at 8% for 5 years | Careful analysis, exact number from the calculator, second check shown. |
| **A vague, tricky question**: late refund for a faulty product | First attempt is not sure enough, so it is **passed up**. The answer uses `refund_rules.md` and says which part the rules don't cover. |

3. Click **Catch a made-up answer** to see the hallucination check.
4. Switch from **Simple** to **Engineer** view to see confidence scores, tokens, cost per step and the full trace.
5. Ask the same question twice: the second answer comes from the cache at zero cost.

---

## Results

Measured with the built-in 21-question benchmark (`POST /api/benchmark`): simple facts, company-rule questions, money/math questions and deliberately vague questions that should be passed up.

| Metric | Result |
| :--- | :--- |
| Benchmark accuracy | **100%** (21 / 21) |
| Cost vs. sending everything to the big model + checker | **about 47% lower** |
| Simple fact, live ("capital of Gujarat") | Quick answer, ~1.2 s, ~83% cheaper than the big-model pipeline |

**How to read these numbers honestly:**
- The benchmark runs in the deterministic built-in mode so it gives the same result every time. Cost is computed from token counts and per-model prices in `backend/pricing.py`.
- The "vs. big model" comparison is labelled in the app as **measured** (we actually ran the same question on the heavy route) or **estimated** (modelled from prices). It is never presented as measured when it wasn't.
- On the public demo, all routes may run on `gemini-3.5-flash-lite` because of free-tier API limits. Cost figures assume the production setup, where moderate and careful questions use a larger model.

---

## What makes it different

- **Confidence-gated escalation**: cheap first, stronger only when needed, with the reason shown ("Quick answer was 63% sure (needs 75%), so it went to Look it up").
- **Answers grounded in company documents**: the Look-it-up and Careful routes answer only from the uploaded documents and say clearly when a part isn't covered, instead of inventing general legal advice.
- **Exact math, not guessed math**: numbers go through a locked-down calculator (Python `ast` allow-list, no file, network or OS access), not the model.
- **Honest labelling**: every answer shows where it came from (live AI, built-in engine, or cache) and whether the second check actually ran. If the AI is busy, it says "Not checked (AI busy)" instead of pretending.
- **Never crashes in a demo**: if the AI API times out or hits its quota, NeuroRoute falls back to a built-in answer engine and says so.
- **Learns over time**: if a category of questions keeps getting passed up, it starts those questions on the stronger route directly.
- **Two views**: Simple view in plain language for anyone, Engineer view with all the internals.

---

## How NeuroRoute meets the SNH-AI-02 brief

| Challenge requirement | Where it is in NeuroRoute |
| :--- | :--- |
| Estimate complexity and risk of each query | `backend/estimator.py` (+ learned router `learned_router.py`); shown as the first step of every trace |
| At least 3 distinct execution pathways | Quick answer / Look it up / Careful analysis (`backend/router.py`) |
| Tool use inside a pathway | Safe calculator (`backend/sandbox.py`) and document search (`backend/rag.py`) |
| Confidence estimate on every answer | `confidence` field on every response; live rule in `backend/llm_client.py` |
| Automatic escalation when confidence is low | Pass-up below 0.75, max 2 hops, reason shown in the UI |
| Verification of risky answers | Second check on the Careful route, with honest "Not checked" labels when it can't run |
| Self-optimization over time | Per-category thresholds that adapt from past escalations (`backend/policy.py`) |
| Measured cost / latency vs. a fixed heavy pipeline | Per-request baseline comparison and the 21-question benchmark |
| Observable, demo-able system | Next.js dashboard with step-by-step pathway, trace inspector and telemetry |

---

## Architecture

```text
Next.js dashboard (Vercel)
        |
        v
FastAPI backend (Render)
  1. Cache check            database.py  (exact + similar-question cache, SQLite)
  2. Difficulty + risk      estimator.py (+ optional learned router)
  3. Learned policy         policy.py    (per-category thresholds)
  4. Calculator             sandbox.py   (safe AST evaluator)
  5. Document search        rag.py       (TF-IDF over backend/data/docs)
  6. Model call             llm_client.py (Gemini, per-route timeouts, fallback)
  7. Confidence gate        router.py    (pass up if < 0.75, max 2 hops)
  8. Second check           llm_client.py (verifier, careful route only)
  9. Trace + cost           database.py, pricing.py
```

| Part | Tech |
| :--- | :--- |
| Backend | Python, FastAPI, Pydantic, SQLite, scikit-learn, slowapi |
| AI | Google Gemini (`gemini-3.5-flash-lite`, `gemini-3.5-flash`) via `google-genai` |
| Frontend | Next.js 15, TypeScript, Tailwind CSS, react-markdown |
| Hosting | Render (backend), Vercel (frontend) |

### Main API endpoints

| Endpoint | Purpose |
| :--- | :--- |
| `POST /api/infer` | Answer a question (returns route, steps, confidence, cost, trace) |
| `POST /api/infer/stream` | Same, streamed step by step |
| `GET /api/telemetry` | Totals: requests, savings, escalation rate, recent traces |
| `POST /api/benchmark` | Run the 21-question benchmark |
| `GET /api/docs`, `POST /api/docs/upload` | List / add company documents (.md, .txt) |
| `POST /api/policy/reset` | Reset the learned thresholds before a demo |
| `GET /api/health` | Status and live / built-in mode |

Full interactive docs: `/docs` on the backend URL.

---

## Run it locally

Needs Python 3.11+ and Node 18+.

**Backend**
```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # then put your GEMINI_API_KEY in .env (optional)
uvicorn main:app --port 8000
```

**Frontend**
```bash
cd frontend
npm install
npm run dev                 # opens http://localhost:3000
```

Windows one-command launcher: `.\scripts\dev.ps1`

**No API key?** It still works: leave `GEMINI_API_KEY` empty (or set `FORCE_SIMULATION=1`) and the built-in engine answers everything, including documents and math.

**Tests**
```bash
cd backend
FORCE_SIMULATION=1 pytest -q
cd ../frontend && npm run build
```

---

## Key settings

| Variable | Default | What it does |
| :--- | :--- | :--- |
| `GEMINI_API_KEY` | empty | Live Gemini. Empty = built-in engine. |
| `FORCE_SIMULATION` | `false` | Force the built-in engine (demo safety switch). |
| `MODEL_FAST` | `gemini-3.5-flash-lite` | Quick answer model |
| `MODEL_MODERATE` | `gemini-3.5-flash` | Look it up model |
| `MODEL_COMPLEX` | `gemini-3.5-flash` | Careful analysis model |
| `MODEL_VERIFIER` | `gemini-3.5-flash-lite` | Second check model |
| `CONFIDENCE_THRESHOLD` | `0.75` | Below this, the answer is passed up |
| `CONFIDENCE_METHOD` | `live_rule` | How live confidence is scored |
| `LLM_TIMEOUT_S` | `20.0` | Fallback timeout (each route has its own: 15 / 25 / 45 / 30 s) |
| `CORS_ORIGINS` | localhost | Set to the Vercel URL in production |
| `NEXT_PUBLIC_API_URL` | `http://127.0.0.1:8000` | Frontend -> backend URL |
| `ADMIN_API_KEY` | empty | Protects reset / cache / training endpoints |

All settings: `backend/config.py` and `backend/.env.example`.

---

## Scalability and feasibility

- **Cost scales with difficulty, not volume.** Most real traffic is simple; those questions use the cheapest model, so cost per 1,000 questions drops as the share of easy questions rises.
- **Stateless request path.** Each request carries everything it needs; the only shared state is SQLite (traces, cache, policy). Moving to Postgres + Redis is a storage swap, not a redesign.
- **Provider-agnostic.** Model IDs are settings, and `backend/providers/` already has a registry with Gemini, OpenAI-compatible (Ollama / vLLM) and built-in providers.
- **Cache first.** Repeated and near-duplicate questions are answered from the cache at zero model cost.
- **Runs on free tiers today** (Render + Vercel + Gemini free tier), so it is cheap to pilot inside a company.

## Scalability and feasibility

What changes to run this for a real company:

| Today (hackathon) | At scale |
| :--- | :--- |
| SQLite on one server | Postgres for traces, Redis for the cache and rate limits |
| TF-IDF over a few documents | Vector database (e.g. pgvector) for thousands of documents |
| One backend instance | Stateless FastAPI behind a load balancer (all state lives in the database) |
| Gemini only, plus built-in engine | Provider registry already in `backend/providers/` (Gemini, OpenAI-compatible such as Ollama / vLLM, built-in) |
| Free-tier quotas | Paid API tier; routing itself lowers the bill because most questions take the cheap route |

The routing layer sits in front of any model, so a company can adopt it without changing the models it already uses.

---

## Known limitations (honest)

- **Free-tier AI limits.** Gemini's free tier has per-model quotas. When a model runs out, NeuroRoute moves to the next model or the built-in engine and labels the answer accordingly.
- **Cold starts.** Render's free tier sleeps; the first request can be slow.
- **Small document search.** TF-IDF over a handful of documents. A large knowledge base would need a vector index.
- **Single server.** SQLite and the in-memory rate limiter are built for one backend instance.
- **Confidence is a rule, not a probability.** Live confidence is a calibrated rule (wording conflicts, hedging, unchecked math, risk words), tuned on our test questions, not a statistically guaranteed probability.

## What we'd build next

- Real per-question cost from the provider's billing data instead of price tables.
- More providers in the fallback chain (e.g. an open-source model) so quota limits never reach the user.
- Vector search for larger document sets.
- Per-company dashboards and admin controls for thresholds.

---

## Third-party technologies and AI disclosure

As required by the SNH'26 rules, everything not written by me:

| Used | For | License / terms |
| :--- | :--- | :--- |
| Google Gemini API (`gemini-3.5-flash-lite`, `gemini-3.5-flash`) | Generating and checking answers | Google AI terms |
| FastAPI, Pydantic, Uvicorn, slowapi | Backend web server and validation | MIT / BSD |
| scikit-learn, NumPy, joblib | Learned router, TF-IDF search | BSD |
| Next.js, React, Tailwind CSS, lucide-react, react-markdown | Frontend | MIT / ISC |
| Render, Vercel | Hosting | Free tiers |
| AI coding assistants | Help writing and reviewing code and docs | The design, routing logic and every decision here were mine, and I can explain any part of the code. |

The sample company documents in `backend/data/docs/` are fictional and written for this project. No external datasets were used.

---

## Repository layout

```text
backend/            FastAPI app, routing logic, tests (backend/tests)
backend/data/docs/  Sample company documents (refund, leave, API limits, deployment, incidents)
frontend/           Next.js dashboard
docs/               Detailed project report
scripts/            Local launcher
```
