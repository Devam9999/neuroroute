<p align="center">
  <img src="docs/assets/branding/wordmark.svg" alt="NeuroRoute — adaptive AI inference: route, reason, verify" width="900" />
</p>

<h1 align="center">A different computational path for every question.</h1>

<p align="center">Start with the right level of effort. Retrieve evidence when needed. Calculate precisely. Escalate when unsure.</p>

<p align="center">
  <img alt="Next.js 15" src="https://img.shields.io/badge/Next.js-15-18181b?logo=nextdotjs" />
  <img alt="TypeScript" src="https://img.shields.io/badge/TypeScript-typed-3178c6?logo=typescript&amp;logoColor=white" />
  <img alt="FastAPI" src="https://img.shields.io/badge/FastAPI-Python-05998b?logo=fastapi&amp;logoColor=white" />
  <img alt="SQLite" src="https://img.shields.io/badge/SQLite-local-38bdf8?logo=sqlite&amp;logoColor=white" />
</p>

<p align="center">
  <a href="https://neuroroute-virid.vercel.app"><strong>Open the demo</strong></a> ·
  <a href="https://github.com/Devam9999/neuroroute">Source code</a> ·
  <a href="docs/DEVELOPER_SETUP.md">Developer setup</a> ·
  <a href="docs/VALIDATION.md">Validation notes</a>
</p>

![NeuroRoute dashboard with input presets, budget control and execution pathway](docs/assets/screenshots/01-dashboard.png)

## Overview

NeuroRoute is an observable inference router for text-based AI applications. A simple fact can take a fast path; a company-policy question can retrieve local documents; a calculation or ambiguous request can use a calculator and a stronger reasoning/verification sequence.

Built for engineers exploring adaptive AI and internal knowledge assistants, it makes the decision visible: the selected route, confidence, sources, tool results, fallback status and estimated resource use travel with the answer. The central idea is **choosing the processing sequence**, beyond choosing a model.

## Live demo

**[Launch NeuroRoute](https://neuroroute-virid.vercel.app)** — no end-user login is implemented. Select **A simple fact**, **A company-rule question**, **A money calculation**, or **A vague question**, then click **Ask**. Switch to **Engineer** for the full trace.

The frontend and backend health endpoint were reachable during validation on 8 December 2026, after an initial backend timeout. The landing page showed a server-waking state. Public live inference was not exercised; screenshots below come from a verified local production build in **simulated** mode. A health response with a configured key does not prove a model call succeeded. If the public backend is unavailable, follow the [local setup](docs/DEVELOPER_SETUP.md).

## Contents

- [Problem statement](#problem-statement)
- [Proposed solution](#proposed-solution)
- [Key features](#key-features)
- [Application showcase](#application-showcase)
- [How NeuroRoute works](#how-neuroroute-works)
- [System architecture](#system-architecture)
- [Algorithms and technical innovation](#algorithms-and-technical-innovation)
- [Technology stack](#technology-stack)
- [Data and API architecture](#data-and-api-architecture)
- [Security and privacy](#security-and-privacy)
- [Results and validation](#results-and-validation)
- [Potential impact](#potential-impact)
- [Getting started](#getting-started)
- [Deployment](#deployment)
- [Project structure](#project-structure)
- [Limitations and roadmap](#limitations-and-roadmap)
- [Hackathon information](#hackathon-information)
- [Author and acknowledgments](#author-and-acknowledgments)

## Problem statement

A fixed inference pipeline applies the same model sequence to inputs with different needs. An easy fact may incur unnecessary computation; a conflicting policy question may need retrieval and a second check that a single model call cannot provide.

The official [SNH-AI-02 challenge](https://snh.hiringspectov.com/tracks/ai/) asks for adaptive computational pathways, confidence checking, escalation and cost/latency comparison. NeuroRoute implements a text-only interpretation of that brief. It does not implement vision or audio processing.

## Proposed solution

| Path | When selected | Components |
|---|---|---|
| **Quick answer** · `fast` | Simple factual or supported arithmetic questions | Fast model or built-in answer engine; calculator can run before any route |
| **Look it up** · `moderate` | Questions matching company documents | Local retrieval + moderate model or document answer engine |
| **Careful analysis** · `high_risk` | Complex, numeric or escalated questions | Optional retrieval + complex model + verifier path |

The default confidence gate is **0.75**, with up to **two route upgrades**. Ambiguity and schema failures can also trigger upgrades. A projected budget cap can stop escalation, and the final tier can return an explicitly uncertain answer.

## Key features

- **Evidence where it matters.** Local policy retrieval returns the source file and relevant snippets.
- **Exact supported calculations.** A restricted AST evaluator handles arithmetic and common financial wording.
- **Confidence-driven escalation.** Weaker routes can hand off to stronger processing, with a reason in the trace.
- **Visible fallback.** `live`, `simulated` and `mixed` modes distinguish external generation from the built-in engine. Offline verifier checks are labeled as skipped.
- **Adaptive starting routes.** Recent category escalation history can promote future queries; an optional logistic regression classifier can learn route labels from stored traces.
- **Repeat-query cache.** Exact and guarded similarity lookups reuse answers with zero reported model tokens/cost on a cache hit.
- **Inspectable execution.** Completed steps stream to a pathway view; Engineer mode exposes tokens, estimated cost, confidence, sources and comparison basis.
- **Useful controls.** Budget preference, escalation caps, session context, JSON-schema output, feedback, document upload and trace export are implemented.

## Application showcase

All captures below are genuine local screenshots. **The built-in engine is visible; no external model was called.** [Asset provenance and additional mobile/document captures](docs/ASSET_INDEX.md).

<details open>
<summary><strong>1 · Fast answers with a visible route</strong></summary>

![Fast factual answer and its completed computational pathway](docs/assets/screenshots/02-fast.png)

The France preset returns Paris through the fast route. Confidence and resource figures remain visible.
</details>

<details>
<summary><strong>2 · Answers grounded in company documents</strong></summary>

![Leave carryover answer with local policy citations](docs/assets/screenshots/03-retrieval.png)

The leave question retrieves the sample policy and cites the five-day carryover rule.
</details>

<details>
<summary><strong>3 · Calculator-backed compound growth</strong></summary>

![Compound growth answer with exact AST calculator output and offline verification label](docs/assets/screenshots/04-calculator.png)

₹10,000 at 8% for five years produces **14693.280768**. The screen also states that the live second check did not run.
</details>

<details>
<summary><strong>4 · Escalation for conflicting conditions</strong></summary>

![Refund conflict showing route escalation and a partially answered result](docs/assets/screenshots/05-escalation.png)

A late cancellation combined with a faulty product upgrades processing and identifies what the documents do not settle.
</details>

<details>
<summary><strong>5 · Engineer view and execution evidence</strong></summary>

![Engineer view exposing route, confidence and step details](docs/assets/screenshots/06-engineer.png)

Inspect the component sequence and mode instead of relying on the answer alone.
</details>

<details>
<summary><strong>6 · Reproducible benchmark checks</strong></summary>

![Simulated 21-query benchmark results and fixed-pipeline comparison](docs/assets/screenshots/08-benchmark.png)

The benchmark shows the cases and comparison basis, including escalation overhead. Its check pass rate is not general model accuracy.
</details>

## How NeuroRoute works

```mermaid
flowchart LR
    Q[Question] --> E[Estimate and plan]
    E --> F[Fast]
    E --> R[Retrieve and answer]
    E --> H[Reason and verify]
    F --> G{Confidence gate}
    R --> G
    G -->|upgrade if allowed| H
    G -->|sufficient or capped| O[Answer and trace]
    H --> O
```

This is a simplified path view; the [complete workflow](docs/assets/diagrams/02-workflow.svg) includes cache exits, policy decisions and intermediate upgrades. Retrieval and tool outputs are supplied as context. The high-risk path can retry once after a failed verifier assessment. Both synchronous JSON and SSE use the same inference generator. SSE provides completed-step events and answer chunks; answer text chunks are emitted after the final answer has been constructed.

## System architecture

![Implemented NeuroRoute system architecture](docs/assets/diagrams/01-system.svg)

The browser calls the **Next.js `/backend` proxy**. It rewrites requests to **FastAPI**, which coordinates routing, document retrieval, the calculator, optional external models and SQLite persistence. The built-in engine supports no-key demonstrations and provider failures. This is a modular backend application with local state; there is no queue or external vector database.

[Eight architecture, workflow, data, security and deployment diagrams](docs/ASSET_INDEX.md#diagrams) are available as editable Mermaid plus SVG/PNG exports.

## Algorithms and technical innovation

**Interpretable routing.** Fixed weights score length, domain keywords, analytical/numeric signals and conflicting conditions. Budget preference shifts the score by `0.42 × (preference − 0.5)`. Initial cutoffs are 0.36 and 0.68; document relevance, a trained router and learned policy can revise the choice. Risk and complexity currently share the same score.

**Lightweight retrieval.** Three-line document chunks use TF-IDF cosine similarity plus unique-token overlap: `score = min(0.99, 0.7 × cosine + 0.3 × overlap)`. Citations require a default score of 0.25. There is no document embedding service or vector database in this retrieval path.

**Tool-backed math.** Supported compound growth translates to `P × (1 + r/100)^n`; the AST interpreter evaluates it without arbitrary Python execution. It allows selected arithmetic/statistics operations, rejects imports/attributes and bounds sequences, integers and powers.

**Adaptation from outcomes.** A recent escalation moving average adjusts category promotion thresholds. An optional scikit-learn logistic regression classifier uses a 256-value hash vector plus five structural features to predict routes from trace labels. This trains a small router, not a language model.

```text
check cache → estimate and plan → run selected components
while weaker route needs escalation and fewer than two upgrades:
    check projected budget → upgrade and run
finalize provenance and comparison → store trace
```

Confidence is a heuristic, not a proven probability of correctness. The contribution is integrating these decisions into an observable adaptive inference loop. [Source modules](backend/router.py) and [validation caveats](docs/VALIDATION.md) make the limits inspectable.

## Technology stack

| Layer | Technologies | Role |
|---|---|---|
| Interface | Next.js 15, React 19, TypeScript | Single-page App Router dashboard, typed contracts |
| Presentation | Tailwind CSS 3, lucide-react, react-markdown, custom SVG/CSS charts | Dark UI, icons, answers and observability |
| API | Python, FastAPI, Pydantic v2, Uvicorn | Validated JSON and SSE endpoints |
| Data | SQLite, local Markdown/text and JSON | Traces, sessions, policy, cache, knowledge and pricing |
| External AI | Google GenAI SDK; httpx compatible-provider adapter | Gemini generation/verification; configured provider fallback |
| Algorithms | NumPy, scikit-learn, joblib, Python AST | Similarity vectors, optional logistic router, safe calculations |
| API controls | slowapi, jsonschema, python-multipart, python-dotenv | Rate limiting, output checks, upload and environment loading |
| Verification | pytest, TestClient, TypeScript, Next build, Playwright | Backend tests, compilation and browser smoke checks |
| Hosting | Vercel frontend; Render backend blueprint | Existing public deployment and backend startup configuration |

Default configured models are `gemini-3.5-flash-lite` for fast/verifier and `gemini-3.5-flash` for moderate/complex. The fallback registry has separate model entries. These are repository configuration values; local validation did not establish their current provider availability or billing prices.

## Data and API architecture

The knowledge base contains **five fictional documents** covering leave, refunds, API limits, deployment and incidents. They are example company content, not claims that NeuroRoute implements every policy described in those files. The benchmark has **21 hand-authored cases**. No external training dataset or language-model fine-tuning is included.

SQLite stores nine application tables: traces, policy statistics/events/history, feedback, session messages, model health, query cache and benchmark runs. Relationships are logical references; SQL foreign keys are not declared.

| API | Purpose |
|---|---|
| `GET /api/health` | Read readiness, mode and document count |
| `POST /api/infer` | Return complete answer, route, sources and trace |
| `POST /api/infer/stream` | Stream SSE `step`, `token`, `result` events |
| `GET /api/telemetry`, `GET /api/traces/{id}` | Aggregate metrics and persisted traces |
| `GET /api/docs`, `POST /api/docs/upload` | List / upload local knowledge documents |
| `POST /api/benchmark` | Run deterministic comparison suite |
| `POST /api/feedback` | Record answer feedback |
| `GET /api/policy/history`, `POST /api/policy/reset` | Inspect / reset category policy |
| `GET /api/router/status`, `POST /api/router/train` | Inspect / train optional route classifier |
| `DELETE /api/cache` | Clear cached answers |

Example request body for `/api/infer`:

```json
{
  "query": "How many unused leave days can I carry over to next year?",
  "budget_preference": 0.5,
  "force_simulation": true
}
```

Responses include `route`, `execution_mode`, `answer`, `confidence`, `rag_sources`, `tool_outputs`, `steps`, token/cost totals and `baseline_comparison`. See the [schemas](backend/schemas.py) for optional history, JSON output and budget fields. Backend interactive API docs are available at `/docs` when that service is ready.

## Security and privacy

The implementation has Pydantic validation, parameterized database operations, a calculator AST allow-list, upload filename/type/UTF-8 checks, inference rate limiting and optional `X-Admin-Key` protection for administrative actions. Secrets belong in backend environment variables; no private credentials are required for simulation.

**Use this public demo with synthetic questions.** There is no end-user authentication or tenant isolation. Uploads are currently unauthenticated, telemetry exposes stored prompts, and admin checks are disabled when `ADMIN_API_KEY` is empty. Session IDs are not an authentication boundary. Live mode sends question/context data to a provider; stored prompts have no retention/encryption feature. The thread-based calculator timeout does not forcibly terminate executing work.

These controls support a demonstration; they do not establish production security or regulatory compliance.

## Results and validation

Post-development validation on **8 December 2026**, source commit `0467b03`:

| Check | Reproduced result |
|---|---|
| Backend tests | **92 passed**, 0 failed, 0 skipped |
| Frontend production build | **Passed** on Next.js 15.5.29 |
| TypeScript check | **Passed** |
| Built-in simulated benchmark | **21/21 checks passed** |
| Modeled cost vs fixed comparator | **24.45% lower** across the 21 cases |
| Modeled average latency | **562.60 ms vs 669.40 ms**; 15.96% lower |

![Modeled token cost for the saved 21-case simulated benchmark](docs/assets/charts/modeled-cost.svg)

**Read the numbers by their basis.** Benchmark generation is deterministic simulation, including the mode called “measured,” which runs a second simulated heavy path. Token prices are approximate configured estimates. Reported latency sums model/step values and differs from HTTP wall time. The check pass rate is not general factual accuracy; several cases check route/citation/tool conditions rather than full answer correctness. Escalated questions can cost more than the fixed comparator.

![Actual local HTTP wall times from individual simulated smoke requests](docs/assets/charts/local-http.svg)

The HTTP chart contains one local observation per scenario, with capped simulation sleeps; it is not a live-provider speed claim. Standalone lint remains unconfigured. [Validation details and representative tokens](docs/VALIDATION.md) · [Source data](docs/assets/charts/validation-data.json).

## Potential impact

An internal assistant could reserve stronger processing for questions that need evidence or checking, while keeping routine requests inexpensive. Engineers can inspect why a path ran and evaluate the cost of extra verification. Actual customer savings, adoption, revenue and productivity impact have not been measured.

## Getting started

Requires Python 3.11+ and Node.js compatible with Next.js 15. Install backend requirements in a virtual environment and frontend dependencies with `npm ci`. Run FastAPI from `backend/`, then Next.js from `frontend/`.

```bash
# Backend, after activating your virtual environment
cd backend
pip install -r requirements.txt
uvicorn main:app --host 127.0.0.1 --port 8000

# Frontend, in a second terminal
cd frontend
npm ci
npm run dev
```

No Gemini key is needed for the built-in engine. Set `FORCE_SIMULATION=1` explicitly for reproducible offline demonstrations. Use a fresh `DB_PATH` when preserving existing records. The actual frontend proxy setting is **`API_URL`**, defaulting to the local backend; the client uses `/backend` requests.

[Complete Windows / POSIX setup, environment configuration, database precautions, smoke checks and tests →](docs/DEVELOPER_SETUP.md)

## Deployment

The documented frontend is hosted at [neuroroute-virid.vercel.app](https://neuroroute-virid.vercel.app); the backend health URL is [neuroroute-8u3o.onrender.com/api/health](https://neuroroute-8u3o.onrender.com/api/health). Initial backend access timed out, followed by a successful health response; account plan and uptime were not audited.

[`render.yaml`](render.yaml) starts Uvicorn and declares a persistent disk for SQLite. This configuration does not prove a free hosting plan or persistence for uploaded documents, which use a separate document directory. Vercel needs the Next.js server rewrite and an appropriate `API_URL`. No new deployment or cloud resource is required to inspect the source or run locally.

## Project structure

```text
backend/
  main.py               FastAPI endpoints and API controls
  router.py             Shared inference / SSE generator
  estimator.py          Complexity and initial route rules
  llm_client.py         External calls, confidence, fallback, verifier
  rag.py / sandbox.py   Local retrieval and restricted math
  policy.py             Category adaptation and feedback
  learned_router.py     Optional classifier training and prediction
  database.py           SQLite persistence and cache
  pricing.py            Central token-cost calculations
  benchmark.py          21-case comparison suite
  providers/            Gemini, compatible HTTP and simulated adapters
  data/docs/            Five fictional knowledge documents
  tests/                Backend verification suite
frontend/src/
  app/                  Single-page dashboard and styling
  components/           Pathway, telemetry, impact and introduction
  context/              Simple / Engineer view state
  lib/                  API client and formatting
  types/                Mirrored TypeScript contracts
docs/assets/            Genuine screenshots, diagrams and labeled charts
scripts/dev.ps1         Existing Windows launcher
```

## Limitations and roadmap

**Current limits:** text input only; small lexical knowledge base; heuristic confidence; finite offline facts; approximate cost tables; simulated benchmark timing; optional classifier without a supplied trained artifact; SQLite and per-process rate limits; anonymous shared-data operations. Cache entries are not automatically invalidated by document edits, and semantic cache settings require stronger segregation. Budget caps limit projected escalation rather than all request spending.

**Future work:** secure knowledge/trace access and session ownership; corpus-aware cache invalidation; independent held-out quality evaluation; real-provider controlled A/B measurements; complete cost accounting; better retrieval for larger document sets; shared storage/rate limits for multiple backend instances. These are proposed improvements, not completed functionality.

## Hackathon information

| Item | Project mapping |
|---|---|
| Competition | SpectoV National Hackathon 2026 · SNH’26 |
| Track | AI, as recorded in project documents; participant registration not independently inspected |
| Challenge | **SNH-AI-02** |
| Official title | **NeuroRoute: Self-Optimizing AI Inference Architecture** |
| Participation | Solo project by Devam, as supplied by the owner |

The [official challenge](https://snh.hiringspectov.com/tracks/ai/), [presentation format](https://snh.hiringspectov.com/submission/format/) and [rules](https://snh.hiringspectov.com/rules/) describe the submission context. Full registered name and assigned submission Project ID require owner confirmation; no placeholder registration details are published here.

## Author and acknowledgments

Built by **Devam** · [GitHub profile](https://github.com/Devam9999). Complete registered name has not been independently verified from participant materials.

NeuroRoute uses Google Gemini / the Google GenAI SDK, FastAPI, Pydantic, Uvicorn, slowapi, scikit-learn, NumPy, joblib, Next.js, React, Tailwind CSS, lucide-react and react-markdown, along with their supporting dependencies. Hosting references are Vercel and Render. The sample company documents are fictional project content; no external training dataset is claimed.

**AI-use disclosure:** the original project documentation states that AI coding assistants helped write and review code and documentation. The participant remains responsible for the design, implementation and ability to explain it. Third-party models/services remain governed by their own terms. No repository license has been added or inferred.

The documentation wordmark is an original routing-inspired treatment using the application's existing palette; it is not an official hackathon logo.
