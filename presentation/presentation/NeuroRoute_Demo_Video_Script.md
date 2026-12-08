# NeuroRoute demonstration video script

Target: **4:50 (290 seconds)**, below the official five-minute maximum. This is a production blueprint and narration draft, not generated audio or video. Use a natural professional male Indian English neural voice in the later authorized video task. Actual synthesized duration must be measured and adjusted later without cutting the evidence caveats.

Use selected slides and genuine browser recordings instead of trying to narrate all 25 slides. Most of the timeline belongs to the actual application. Source screenshots remain labeled local/simulated. Never manipulate the DOM or hide mode/verifier limitations.

Before recording: use a disposable local database with FORCE_SIMULATION=1, independent query contexts and fresh-cache state for route examples. Do not reset participant/production state. Capture 1920×1080 at 30 fps later. No login is required locally. If the public backend is unavailable, keep the local source label. Streamed steps are completed steps, and answer chunks follow final processing.

## Scene 01: Introduction (0:00–0:20, 20s)

- Selected slides: 1.
- Application screen / user actions: No app interaction. Display slide 1 after the owner fills the identity fields.
- Exact input: `No query`.
- Expected verified output: NeuroRoute identity and text-inference purpose.
- Assets: slide_01.png.
- Transition: Fade from title into the problem. Keep identity text readable.

**Proposed narration**

Hello, I am Devam. NeuroRoute chooses how much computation an AI question needs. It can answer quickly, retrieve a local policy, or use a calculator and stronger reasoning. This demonstration shows the working application and the evidence behind its decisions.

## Scene 02: Problem and solution (0:20–0:45, 25s)

- Selected slides: 2, 5.
- Application screen / user actions: Briefly show the fixed-sequence problem, then the three implemented pathways.
- Exact input: `No query`.
- Expected verified output: Different questions select different component sequences.
- Assets: slide_02.png; slide_05.png.
- Transition: Use a clean cut between the conceptual comparison and implemented routes.

**Proposed narration**

A short factual question and a conflicting policy question need different work. Sending both through one fixed sequence can waste effort or miss useful evidence. NeuroRoute estimates difficulty, considers a budget preference, then selects a fast, document-grounded or careful path. The route remains visible with the answer.

## Scene 03: Architecture and innovation (0:45–1:10, 25s)

- Selected slides: 8, 10.
- Application screen / user actions: Show the component diagram, then move to the actual local browser.
- Exact input: `No query`.
- Expected verified output: Next proxy, FastAPI, local retrieval/tool/storage and bounded gate.
- Assets: slide_08.png; slide_10.png.
- Transition: Dissolve from architecture to a fresh browser capture, not an invented UI animation.

**Proposed narration**

The browser reaches a FastAPI orchestrator through Next.js. Local documents supply policy context, a restricted math interpreter handles supported calculations, and SQLite stores traces and policy state. The confidence gate can upgrade an uncertain request. These examples run with the built-in engine, and the offline labels stay visible.

## Scene 04: Fast factual request (1:10–1:35, 25s)

- Selected slides: 6.
- Application screen / user actions: Fresh disposable local DB/cache. Simple view. Click A simple fact, then Ask. Wait for final result and inspect the route.
- Exact input: `What is the capital of France?`.
- Expected verified output: Answer Paris; fast route.
- Assets: assets/02-fast.png; live local recording.
- Transition: Keep the input and result in the same recording. Pause on fast route.

**Proposed narration**

First, ask the capital of France. NeuroRoute chooses the fast route and returns Paris. The pathway shows the completed processing, while the answer includes its mode and confidence. This is a small factual example from the built-in engine. It does not demonstrate a successful external provider call.

## Scene 05: Policy retrieval (1:35–2:10, 35s)

- Selected slides: 12, 14.
- Application screen / user actions: Click A company-rule question, then Ask. Wait for completion and expand the citation if needed.
- Exact input: `How many unused leave days can I carry over to next year?`.
- Expected verified output: Moderate route; leave_policy.md; five unused days into Q1.
- Assets: assets/03-retrieval.png; slide_12.png.
- Transition: Move from the route to the source panel without hiding the offline badge.

**Proposed narration**

Next, ask how many unused leave days can carry over. NeuroRoute uses the moderate path and retrieves the fictional company leave policy. The answer cites the local file and reports a five-day carryover into the following first quarter. The useful difference is evidence: the viewer can inspect the document behind the statement. The knowledge base contains five small example documents, not a real employee dataset.

## Scene 06: Exact supported calculation (2:10–2:50, 40s)

- Selected slides: 11, 14.
- Application screen / user actions: Click A money calculation, then Ask. Wait for final answer. Show calculator expression and offline-verifier status.
- Exact input: `If I invest ₹10,000 at 8% a year for 5 years, how much will I have?`.
- Expected verified output: high_risk; AST expression 10000 * (1 + 8/100) ** 5; result 14693.280768.
- Assets: assets/04-calculator.png; slide_11.png.
- Transition: Use a short hold on the expression. Do not imply financial advice or a live verifier pass.

**Proposed narration**

For a calculation, use ten thousand rupees at eight percent for five years. The wording translates into a supported compound-growth expression. The AST calculator evaluates it as fourteen thousand six hundred ninety-three point two eight zero seven six eight. The interface provides the expression and a currency explanation. The careful path also has a verifier stage, but this offline run explicitly says the independent live check did not happen. The exact arithmetic evidence and the skipped model check are different facts.

## Scene 07: Conflicting conditions and escalation (2:50–3:35, 45s)

- Selected slides: 13.
- Application screen / user actions: Click A vague question, then Ask. In Engineer view inspect the escalation step and partial answer.
- Exact input: `Can I get a refund if I cancelled after the deadline but the product was faulty?`.
- Expected verified output: moderate to high_risk; earlier confidence 0.62 below 0.75; final partial confidence 0.70.
- Assets: assets/05-escalation.png; slide_13.png.
- Transition: Keep the route upgrade, partial label and not-checked badge visible together.

**Proposed narration**

Now combine a late cancellation with a faulty product. The system detects conflicting conditions. It starts with document retrieval, then passes the request to the stronger path because the earlier confidence is below the gate. The final response separates the cancellation policy from the condition the documents do not settle. It remains partially answered and recommends confirming with the relevant team. This is the core behavior: add effort when the request is uncertain, but preserve uncertainty when the available evidence is incomplete. Escalation is bounded, so the system eventually returns rather than reasoning indefinitely.

## Scene 08: Results and limits (3:35–4:15, 40s)

- Selected slides: 16, 17, 19.
- Application screen / user actions: Show slide 17 and a brief genuine benchmark table. Avoid extra benchmark clicks within its rate limit.
- Exact input: `POST /api/benchmark in modeled simulation, already verified`.
- Expected verified output: 21/21 built-in conditions, 24.45% modeled cost reduction; 92 tests passed.
- Assets: slide_16.png; slide_17.png; slide_19.png; assets/08-benchmark.png.
- Transition: Keep the modeled label on screen for the entire numeric claim.

**Proposed narration**

Validation passed ninety-two backend tests, the frontend production build and TypeScript checking. The twenty-one-case suite passed its built-in checks and showed a twenty-four point four five percent reduction in modeled token cost. Both benchmark modes simulate generation. This is not general factual accuracy or a provider bill. Escalated questions can cost more. The current prototype also needs stronger shared-data access controls and a held-out live evaluation before stronger production claims.

## Scene 09: Conclusion and access (4:15–4:50, 35s)

- Selected slides: 20.
- Application screen / user actions: Show closing slide and readable QR codes. End at 4:50 with no further mandatory content.
- Exact input: `No query`.
- Expected verified output: Links to documented frontend and source repository.
- Assets: slide_20.png.
- Transition: Hold the final links and QR codes. Fade out within the final two seconds.

**Proposed narration**

NeuroRoute demonstrates an inspectable way to adapt computation to a question. A simple request can stay fast. A policy answer can show its source. A calculation can show exact tool evidence, and a conflicting request can escalate while keeping its limits visible. The source code and documented frontend are linked here. If the public backend is waking, the local simulation provides a reproducible demonstration. Thank you for reviewing the project.

## Later production checks

Generate narration and subtitle timings from the same final script. Check actual spoken duration, pronounce NeuroRoute clearly, and retain breathing space during route changes. Keep audio levels consistent and avoid background music masking speech. Recheck the final browser result rather than assuming a future response matches the saved screenshot. The identity placeholders must be replaced before title-slide footage. No audio, subtitle track or demonstration video is produced in this task.
