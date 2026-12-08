# NeuroRoute ? final video script

Target and assembled timeline: 4:50. Synthesized neutral product narration; not Devam's recorded voice. Genuine local application, FORCE_SIMULATION=1. No live provider invocation is claimed.

## Scene 01: Adaptive inference, visible decisions (0:00?0:15)

Visual: master presentation slide(s) [1]. Duration 15.00 seconds.

NeuroRoute chooses how much computation an AI question needs. Developed by Devam for the SpectoV National Hackathon, it makes each routing decision visible.

## Scene 02: Different questions, different effort (0:15?0:35)

Visual: master presentation slide(s) [2, 4]. Duration 20.00 seconds.

A capital-city question, a company policy, and an uncertain refund dispute need different work. For engineers building knowledge assistants, a fixed heavy pipeline can waste effort. A lightweight answer alone can also miss essential evidence.

## Scene 03: Choose components before spending more (0:35?0:56)

Visual: master presentation slide(s) [5]. Duration 21.20 seconds.

NeuroRoute estimates complexity and risk, considers a budget preference, then selects a fast, document-grounded, or careful pathway. It exposes confidence, processing steps, token estimates, and a fixed-heavy comparison. Low confidence can automatically trigger a stronger route.

## Scene 04: A bounded, inspectable orchestrator (0:56?1:32)

Visual: master presentation slide(s) [8, 10]. Duration 36.33 seconds.

The Next.js interface reaches a Python FastAPI backend. Local Markdown documents provide retrieval context, a restricted arithmetic interpreter handles calculations, and SQLite stores traces and policy state. Routing combines explicit rules, lexical retrieval, and confidence checks. Escalation allows at most two upgrades. Confidence is heuristic, rather than a calibrated probability. These demonstrations run locally with the built-in simulation engine.

## Scene 05: Fast answers and document evidence (1:32?2:24)

Visual: genuine 1920?1080 Playwright recording, cropped to central content for legibility. Duration 52.37 seconds.

First, ask the capital of France. The fast path answers Paris. Its completed pathway, confidence, and execution mode remain visible. This example uses the built-in engine, rather than an external model. Next, ask how many unused leave days can carry over. The moderate path retrieves the local leave policy. Its answer permits five unused days into the following first quarter, and cites the source file. The engineer view exposes the retrieved evidence. These are fictional company documents, not employee records. The difference is the work performed: a simple fact needs less processing; a policy answer needs its supporting document.

## Scene 06: Supported arithmetic with tool evidence (2:24?3:10)

Visual: genuine 1920?1080 Playwright recording, cropped to central content for legibility. Duration 45.53 seconds.

Now enter ten thousand rupees, eight percent annual growth, and five years. NeuroRoute selects its careful, high-risk pathway. The calculation becomes principal multiplied by one plus the rate, raised to the number of years. The result is about fourteen thousand six hundred ninety-three rupees and twenty-eight paise. The engineer view exposes the expression and tool output. An abstract syntax tree check restricts operations; this is not an unrestricted Python terminal. The verifier is explicitly skipped offline. Exact arithmetic is visible, while independent model verification has not occurred.

## Scene 07: Uncertainty, escalation and validation (3:10?4:02)

Visual: genuine 1920?1080 Playwright recording, cropped to central content for legibility. Duration 51.77 seconds.

A harder question asks about a refund after the deadline when the product was faulty. The local policy does not fully resolve that combination. Confidence falls below the gate, so the system escalates from moderate to high risk. The trace records the upgrade. Even after escalation, uncertainty remains: a stronger route does not guarantee correctness. Next, malformed JSON is rejected before inference. Finally, the benchmark runs the authored comparison suite. Its checks and savings are inspectable in the dashboard. Both benchmark modes use simulation here; these are not live-provider measurements. Recorded screen time is also not application latency.

## Scene 08: Verified results, meaningful limits (4:02?4:34)

Visual: master presentation slide(s) [17, 19]. Duration 32.43 seconds.

The saved twenty-one-case simulated benchmark reports twenty-four point four five percent lower modeled cost, and fifteen point nine six percent lower modeled latency than its fixed-heavy baseline. Twenty-one built-in checks pass; that is not general accuracy. Earlier validation passed ninety-two backend tests and the frontend build. Limits include text-only input, uncalibrated confidence, and access-control gaps before production.

## Scene 09: Inspect the project (4:34?4:49)

Visual: master presentation slide(s) [20]. Duration 15.37 seconds.

NeuroRoute makes adaptive inference inspectable: choose useful components, expose evidence, and escalate uncertainty within a bound. Explore Devam's repository and the linked frontend. Thank you.

## Demonstration evidence

| Scenario | Exact input | Observed outcome |
|---|---|---|
| fast | What is the capital of France? | fast ? fast; confidence 0.89; simulated |
| retrieval | How many unused leave days can I carry over to next year? | moderate ? moderate; confidence 0.91; simulated |
| calculator | If I invest â‚¹10,000 at 8% a year for 5 years, how much will I have? | high_risk ? high_risk; confidence 0.8; simulated |
| escalation | Can I get a refund if I cancelled after the deadline but the product was faulty? | moderate ? high_risk; confidence 0.7; simulated |

JSON validation: the supported Engineer JSON schema editor receives `{ invalid json }`; the actual UI returns ?Invalid JSON syntax in schema editor.? before an inference request. The benchmark uses the actual Run Benchmark action. API response artifacts are under recordings/.

Scene controls and holds are in record_browser.cjs. Frame time is not a latency measurement. Source visuals, narration and captions are combined without changing application HTML, logic or returned values.

## Claim sources

- Architecture/algorithms: project_analysis/TECHNICAL_ARCHITECTURE.md and ALGORITHM_AND_DATA_ANALYSIS.md; backend/router.py, estimator.py, rag.py, sandbox.py, schemas.py.
- Results: project_analysis/TESTING_AND_RESULTS.md, actual saved benchmark artifacts, and recordings/benchmark.json.
- Identity and rules: project_analysis/HACKATHON_REQUIREMENTS.md; Devam is owner supplied. Full registered name and participant receipt not provided.
- Presentation visuals: original presentation/rendered/slide_01,02,04,05,08,10,17,19,20.png. Video-only title omits unavailable registration fields; original master is preserved.