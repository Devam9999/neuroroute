# NeuroRoute speaker notes

25 slides: 20 main and five appendix. Native notes in the editable deck contain the same cues and sources. Identity fields on slide 1 require owner completion. These notes support discussion rather than an official time requirement.

## Slide 01: NeuroRoute

### What to say

Hello, I am Devam. NeuroRoute explores a simple question: should every AI request receive the same amount of computation? A capital-city question, a company-policy question and a calculation need different kinds of work. This project chooses a processing path for each input and exposes the decision. During this walkthrough I will show the working interface, explain the routing rules and tools, and separate the verified results from their limitations. The demonstration screenshots use the built-in engine. They show real application behavior without claiming that an external model ran. The registered name and project identifier remain editable for owner completion.

### What this demonstrates

A working text inference routing project with visible provenance.

### Visual to highlight

The original branching vector illustration and editable identity fields.

### Simple terminology

An inference path is the sequence of computational components used to answer one question.

### Transition

Start with the cost of using one fixed sequence for different questions.

### Potential judge question

What does routing mean in this project? It means computational pathways, not geographic navigation.

### Sources

- README.md: Overview and Hackathon information
- backend/schemas.py: RoutePath and InferRequest
- https://snh.hiringspectov.com/tracks/ai/

## Slide 02: Different questions need different effort

### What to say

Consider these two requests. The first asks for the capital of France. The second asks whether a late cancellation still qualifies for a refund when the product was faulty. A fixed heavy pipeline treats both with the same processing structure. The short fact may receive unnecessary computation, while the policy question needs relevant documents and a way to express uncertainty. This is a conceptual comparison, not a claim about a specific competing product. The project measures its own adaptive pipeline against a defined heavy comparator later. The practical aim is to allocate effort according to the question and keep the allocation understandable.

### What this demonstrates

The motivation behind adaptive inference, using concrete input examples.

### Visual to highlight

The contrast between a short fact and a policy conflict entering the same heavy pipeline.

### Simple terminology

A fixed pipeline runs the same sequence of components for every request.

### Transition

The next slide identifies who would need this visibility.

### Potential judge question

Does a large model always cost the same for both questions? No. Token use varies. The issue is applying the same component sequence.

### Sources

- backend/benchmark.py: BENCHMARK_SUITE
- project_analysis/PROJECT_UNDERSTANDING.md: Problem and intended users
- Official SNH-AI-02 problem statement

## Slide 03: Built for engineers and knowledge assistants

### What to say

The primary audience is an engineer building an AI application. That engineer wants to know why a request used retrieval, a calculator or a stronger model. A second use case is an internal knowledge assistant answering from company policies. The user needs a source and a clear statement when the source does not settle the question. Judges form another audience because they need inspectable evidence rather than an unexplained answer. These are intended stakeholders. I am not claiming deployed customers or measured productivity gains. The repository maps this work to the AI track and the official SNH-AI-02 challenge. The participant registration record still needs owner confirmation.

### What this demonstrates

Intended stakeholders and practical use cases, without claiming customers.

### Visual to highlight

Each stakeholder connects to a specific decision or output.

### Simple terminology

Observability means being able to inspect what the system did and why.

### Transition

Now compare the execution choices rather than marketing claims about other products.

### Potential judge question

Who has used it commercially? No customer adoption was verified.

### Sources

- project_analysis/PROJECT_UNDERSTANDING.md
- project_analysis/HACKATHON_REQUIREMENTS.md
- https://snh.hiringspectov.com/tracks/ai/

## Slide 04: One fixed path hides useful decisions

### What to say

This table compares two execution structures. The fixed heavy comparator always takes the complex generation and verifier sequence. NeuroRoute can choose different components, including document lookup and math evaluation. The routing rules and returned trace make those choices visible. This slide does not establish that every adaptive request is cheaper or faster. In fact, escalation can add work that makes a request more expensive than going directly to the heavy route. The later result slides preserve that outcome. The reason to build an adaptive system is to study the trade-off across a workload, with defined inputs, a defined comparator and transparent accounting.

### What this demonstrates

A conceptual comparison of execution structures, not a competitor benchmark.

### Visual to highlight

The rows for retrieval, tool use and extra verification.

### Simple terminology

A component is a model call, retriever, calculator or verifier step.

### Transition

That leads to the implemented solution.

### Potential judge question

Is this a comparison with a commercial router? No. It compares this project's adaptive and fixed processing structures.

### Sources

- backend/router.py: iter_inference
- backend/benchmark.py: run_benchmark_suite
- backend/pricing.py: fixed_heavy_baseline_cost_usd

## Slide 05: Choose components before spending more

### What to say

The implemented solution has three route identifiers. Fast handles short questions. Moderate retrieves company documents before answering. High risk uses the complex model tier and a verifier path, with optional retrieval and calculator evidence. The calculator can run before a model on any route, so small arithmetic does not automatically require the strongest path. A request also carries a budget preference. The output contains the answer and its supporting trace, including the route, sources, tool results and fallback status. The component sequences are explicit conditional code. This is not a general system that invents an arbitrary graph or proves a globally optimal computation plan.

### What this demonstrates

The three implemented pathways and their outputs.

### Visual to highlight

The fast, moderate and high_risk lanes, with calculator support across routes.

### Simple terminology

RAG means retrieving relevant text and supplying it as context for an answer.

### Transition

The interface makes those paths visible.

### Potential judge question

Are complex and high_risk different routes? high_risk is the route ID. complex names the model and pricing tier inside it.

### Sources

- backend/schemas.py: RoutePath
- backend/router.py: iter_inference
- backend/sandbox.py

## Slide 06: The working console explains each answer

### What to say

This is a genuine screenshot of the production frontend running locally. The presets provide stable demonstration questions. The budget slider expresses a preference between cheaper and stronger initial processing. The execution panel lets the user inspect the completed pathway. Simple view explains it in ordinary language, while Engineer view exposes detailed metrics. These captures use the simulated backend, and that status remains visible. I have not replaced the application screen with a design mockup or altered its answer text. The panel helps a viewer connect the input to the route and then to the resulting evidence, rather than treating the final paragraph as the only output.

### What this demonstrates

A genuine local application interface.

### Visual to highlight

The presets, budget control and pathway inspector in the screenshot.

### Simple terminology

A trace is the ordered record of the components that ran.

### Transition

The next slide summarizes the capabilities that create that evidence.

### Potential judge question

Were these screenshots taken from a real app? Yes. They come from the validated local production build with simulated inference.

### Sources

- docs/assets/screenshots/01-dashboard.png
- project_analysis/evidence/browser.json
- frontend/src/app/page.tsx

## Slide 07: Evidence and escalation drive the experience

### What to say

The strongest features are connected. Document retrieval gives the answer a local source. The calculator supplies numeric evidence. The confidence gate decides whether a weaker route should upgrade. If an external service fails or no key exists, the built-in engine provides an explicitly labeled alternative. Exact and similarity caching can reuse eligible answers. Policy adaptation can change the starting route when a category repeatedly escalates. The UI also supports structured JSON, feedback, conversation context and trace export. These features are implemented, but their validation differs: local scenarios and tests cover much of the logic, while actual live-provider verification was not run during this validation.

### What this demonstrates

Six implemented features and their user-facing value.

### Visual to highlight

Document citations, exact math and explicit skipped-verifier labels.

### Simple terminology

A fallback is an alternative execution method used when the primary service is unavailable.

### Transition

Here is how the components fit together.

### Potential judge question

Does the fallback answer arbitrary questions? No. It has finite facts, document answers and supported calculator behavior.

### Sources

- project_analysis/FEATURE_INVENTORY.md
- backend/offline_answers.py
- backend/policy.py
- frontend/src/app/page.tsx

## Slide 08: A modular backend coordinates the pathway

### What to say

The browser sends requests to the same-origin backend proxy in Next.js. The server rewrite uses API_URL to reach FastAPI. The inference generator then coordinates the estimator, local retriever, math tool and model client. SQLite holds traces, policy state, cache entries and sessions. The knowledge documents remain local files. In live mode the model client calls Gemini and has a registry fallback for configured providers. In simulation it uses the built-in engine. This is a modular monolith, not a collection of independently deployed microservices. The diagram shows the components the source actually contains, with no invented queue, external vector database or distributed worker layer.

### What this demonstrates

The actual component architecture and communication boundaries.

### Visual to highlight

Next.js rewrite, FastAPI orchestrator, local tools/storage and optional providers.

### Simple terminology

A monolith is one backend application containing several cooperating modules.

### Transition

Follow one request through that architecture.

### Potential judge question

Why use SQLite? It supports a self-contained demonstration without an external database, at the cost of single-server scaling limits.

### Sources

- frontend/next.config.ts
- frontend/src/lib/api.ts
- backend/main.py
- backend/router.py
- backend/database.py

## Slide 09: Cache, execute, check and terminate

### What to say

Validation comes first. The system builds context, then an exact cache hit can return without running the model path. Otherwise it estimates difficulty, checks document relevance and applies optional learned routing and category policy. Eligible requests may use similarity cache. The selected components run, then confidence, ambiguity and schema checks determine whether an upgrade is needed. The code allows at most two route upgrades and one verifier repair retry. A projected budget can prevent escalation. The strongest route may terminate while still uncertain. The shared generator supports synchronous JSON and SSE. Completed steps stream during processing, but answer chunks are emitted after constructing the final answer, not directly from the provider token stream.

### What this demonstrates

The complete request lifecycle and its conditional exits.

### Visual to highlight

The cache shortcut, escalation loop and final uncertainty branch.

### Simple terminology

SSE is a server-sent event stream delivered over one HTTP response.

### Transition

The central contribution is this bounded decision loop.

### Potential judge question

Can the system reason forever? Route escalation is capped at two upgrades, although provider calls have separate timeouts and retries.

### Sources

- backend/router.py: iter_inference and final token loop
- backend/main.py: infer_stream
- backend/schemas.py

## Slide 10: Escalation responds to uncertainty

### What to say

The engineering contribution is the combination of visible component selection, evidence and bounded escalation. The global confidence gate uses a default threshold of 0.75. Repeated category escalations update a moving average, which can promote future requests to a stronger starting route. An optional classifier provides another starting-route prediction from trace labels. These mechanisms do not retrain Gemini. Also, the category promotion threshold and execution confidence gate are different values in the current code. That distinction matters when explaining self-optimization. The project adapts an execution policy using proxies for repeated difficulty. It does not solve a formally calibrated cost-versus-correctness optimization problem or claim research novelty for the underlying algorithms.

### What this demonstrates

The project's orchestration contribution and two separate adaptation mechanisms.

### Visual to highlight

The confidence gate and the feedback loop that promotes future starting routes.

### Simple terminology

EMA is an exponential moving average that gives recent outcomes more weight.

### Transition

Next, make the scoring and tool mathematics concrete.

### Potential judge question

Is this reinforcement learning? No. It uses explicit routing rules, a moving-average policy and an optional supervised classifier.

### Sources

- backend/router.py: active_threshold and threshold
- backend/policy.py: record_policy_outcome
- backend/learned_router.py

## Slide 11: Simple rules, inspectable mathematics

### What to say

The estimator begins with fixed signals for length, keywords, numeric computation and conflicting conditions. Budget preference shifts the score by 0.42 times the difference from a balanced value of 0.5. Initial route cutoffs are 0.36 and 0.68. Retrieval combines TF-IDF cosine similarity with unique-word overlap, weighted 0.7 and 0.3. For supported money wording, the calculator translates compound growth into principal times one plus the rate raised to the year count. With ten thousand, eight percent and five years, the result is 14693.280768. These equations describe implemented code. They are not an invented loss function or proof that confidence is statistically calibrated.

### What this demonstrates

Actual estimator, retrieval and calculator equations with a worked example.

### Visual to highlight

The score shift, lexical retrieval score and compound-growth calculation.

### Simple terminology

Cosine similarity compares the direction of weighted term vectors.

### Transition

Those operations depend on a small, explicit data lifecycle.

### Potential judge question

Does risk have a separate learned score? No. The current response uses the same adjusted value for risk and complexity.

### Sources

- backend/estimator.py: estimate_complexity
- backend/rag.py: retrieve
- backend/sandbox.py: translate_money_question and evaluate_expression

## Slide 12: Local documents become traceable context

### What to say

The supplied knowledge base contains five fictional company documents with a combined size of 4,448 bytes. The retriever creates eleven chunks from groups of three nonblank body lines. It lowercases words, removes stopwords and applies simple trailing-s handling. No external training dataset or language-model fine-tuning is supplied. The user query and optional history feed processing. The response, trace, policy state and session messages then persist in SQLite. Nine application tables support those functions. Their references are logical rather than enforced foreign keys. The fictional documents contain example company rules. Their service limits and operational promises must not be mistaken for capabilities implemented by NeuroRoute itself.

### What this demonstrates

Data sources, preprocessing and persistence with verified sizes.

### Visual to highlight

Five fictional files, eleven indexed chunks and nine SQLite tables.

### Simple terminology

TF-IDF weights words using their frequency in a chunk and rarity across chunks.

### Transition

Watch the policy-conflict case use those documents.

### Potential judge question

Where are embeddings used? Similarity cache can use vectors. The document retrieval path itself uses lexical TF-IDF, not a vector database.

### Sources

- backend/data/docs/
- backend/rag.py
- backend/database.py: init_db
- project_analysis/evidence/runtime.json: docs

## Slide 13: A refund conflict triggers a stronger path

### What to say

The exact question asks about a refund after the cancellation deadline when the product was faulty. The condition and contrast create an ambiguity signal. The local run began on moderate, used the refund document, then upgraded to high risk. Its earlier confidence was 0.62 against the 0.75 gate. The final answer separates the cancellation rule from the faulty-product condition and says the documents do not settle the latter. Final confidence is capped at 0.70 for partial coverage. The offline verifier is explicitly not checked. This scenario demonstrates escalation and evidence limits. It does not establish legal correctness or a successful independent live verification.

### What this demonstrates

A complete genuine escalation scenario and partial answer.

### Visual to highlight

The moderate-to-high_risk path and explicit statement that part of the case is not covered.

### Simple terminology

A partial answer identifies which part the available evidence cannot resolve.

### Transition

Other scenarios show exact math and repeat-query reuse.

### Potential judge question

Why return an answer below 0.75? The strongest path terminates and labels uncertainty rather than looping indefinitely.

### Sources

- docs/assets/screenshots/05-escalation.png
- project_analysis/evidence/runtime.json: escalation
- backend/router.py: partial answer cap

## Slide 14: Exact math and cited policies stay visible

### What to say

The calculation scenario translates the investment wording and evaluates it through the AST tool. The displayed amount is 14693.280768, with a rounded currency explanation. The offline label says the extra model check did not run. A separate leave-policy question retrieves the fictional company document and cites the five-day carryover rule. The citation helps a user inspect the source instead of accepting an unexplained statement. These are two distinct evidence mechanisms: the calculator establishes the supported numeric result, while retrieval connects a policy answer to local text. Neither establishes general factual accuracy, legal correctness or an independently completed live verifier pass.

### What this demonstrates

Two additional implemented capabilities with genuine calculator and retrieval screenshots.

### Visual to highlight

The exact calculator output and leave_policy.md citation.

### Simple terminology

A citation identifies the local document used to support the answer.

### Transition

Now separate the implemented controls from the remaining security gaps.

### Potential judge question

Does retrieval prove every answer is correct? No. It supplies relevant local text, and the system still needs to state its coverage limits.

### Sources

- docs/assets/screenshots/04-calculator.png
- docs/assets/screenshots/03-retrieval.png
- backend/rag.py
- project_analysis/evidence/runtime.json: math and rag

## Slide 15: Demo safeguards need stronger access control

### What to say

There are useful safeguards. Pydantic constrains request fields. The math interpreter permits a restricted AST rather than arbitrary Python. SQL operations use parameters. Some administrative actions check an environment-configured key, and inference has a rate limit. Provider failures produce labeled fallback results. However, the public application has no end-user login or tenant separation. Uploads can overwrite shared knowledge without an admin check, and telemetry exposes prompts. An empty admin key disables those checks. The calculator waits for a timed thread result but cannot forcibly kill a running thread. These are explicit limits of the current demonstration, so private questions should not be entered into a shared public deployment.

### What this demonstrates

Implemented safety controls alongside concrete production limitations.

### Visual to highlight

The trust boundary around document writes and stored prompts.

### Simple terminology

Authorization checks whether a caller has permission to perform an operation.

### Transition

The evaluation also needs clear boundaries.

### Potential judge question

Is it production secure? No such guarantee is supported. Knowledge writes and private trace access should be secured first.

### Sources

- backend/main.py: _require_admin, upload_doc, telemetry
- backend/sandbox.py: evaluate_expression
- project_analysis/SECURITY_AND_LIMITATIONS.md

## Slide 16: Validation separates behavior from estimates

### What to say

The validation used the existing backend suite, a production frontend build, TypeScript checking and safe local HTTP requests. A separate browser script exercised the current presets and mobile layout. The suite has twenty-one authored cases split into easy, retrieval, high-risk and escalation categories. For reproducibility, benchmark generation always forces simulation, including the mode named measured. The checks verify selected answer substrings, citations, tool values or routing conditions. They are not a comprehensive independent factuality evaluation. All these measurements were collected after development on 8 December. No user study, live-provider controlled performance experiment or production load test was conducted.

### What this demonstrates

The actual validation methodology and scope of each evidence type.

### Visual to highlight

Tests, runtime smoke checks and benchmark estimates shown as separate evidence layers.

### Simple terminology

A smoke test checks that an important workflow runs, rather than proving all possible behavior.

### Transition

Read the next result with those measurement definitions in mind.

### Potential judge question

What does 21 out of 21 mean? Every built-in condition passed, not that all possible answers are correct.

### Sources

- project_analysis/evidence/pytest.xml
- project_analysis/evidence/frontend-build.log
- backend/benchmark.py: _evaluate_accuracy and run_benchmark_suite

## Slide 17: The simulated workload reduces modeled cost

### What to say

Across the twenty-one simulated cases, adaptive modeled cost totals 0.00437961 dollars and the defined comparator totals 0.00579726 dollars. The relative reduction is 24.45 percent. The chart uses millidollars so the values remain readable. Average reported latency is 562.60 versus 669.40 milliseconds, a modeled reduction of 15.96 percent. Separately, ninety-two backend tests passed and the frontend build and typecheck passed. These are different results and should not be merged into an accuracy claim. The two escalation cases cost more than their comparator because they ran an additional route first. This demonstrates a workload-level trade-off rather than guaranteed improvement on every request.

### What this demonstrates

The reproduced aggregate cost result and its important counterexample.

### Visual to highlight

Both bars share the same unit and workload. The escalation counterexample remains visible.

### Simple terminology

Modeled cost is token accounting multiplied by configured prices, rather than an invoice.

### Transition

The implementation and hosting choices explain what can be reproduced locally.

### Potential judge question

Why is the previous 47 percent claim absent? It was not reproduced by the saved current run, so the presentation uses the verified 24.45 percent figure.

### Sources

- presentation/assets/evidence.json: benchmark
- backend/pricing.py
- project_analysis/TESTING_AND_RESULTS.md

## Slide 18: Next.js and FastAPI keep the demo self-contained

### What to say

Next.js, React and TypeScript build the interface. Tailwind supplies styling, while SVG and CSS render the visualizations. The Python API uses FastAPI and Pydantic, with SQLite for local persistence. Google GenAI provides the external model integration. The optional classifier uses NumPy, scikit-learn and joblib. The documented frontend is on Vercel and the backend is on Render. Public frontend access returned HTTP 200, while backend health initially timed out and later returned 200. That successful health response reported live configured, but no public live inference was invoked. The Render configuration declares a disk; the actual plan and uptime were not inspected. Local simulation remains the reproducible demonstration path.

### What this demonstrates

The actual stack and documented deployment, with availability limits.

### Visual to highlight

The server rewrite boundary and local SQLite/files on the backend.

### Simple terminology

A reverse-proxy rewrite forwards a browser request to another service from the server.

### Transition

Here is what the project demonstrates today and what should come next.

### Potential judge question

Is NEXT_PUBLIC_API_URL the current setting? No. The implemented Next rewrite reads API_URL.

### Sources

- frontend/package.json
- frontend/next.config.ts
- backend/requirements.txt
- render.yaml
- project_analysis/evidence/browser-first-pass.json

## Slide 19: A useful prototype with a clear next step

### What to say

The completed value is an inspectable adaptive inference prototype. It routes text questions, retrieves example policies, computes supported math and shows when extra processing was needed. The current limits include heuristic confidence, simulated benchmarks, small English lexical retrieval and shared local state. No customers, revenue or productivity improvement were measured. The first engineering priority is to protect knowledge writes, traces and session ownership, then correct cache boundaries. The next experiment should use real provider calls on a held-out workload with independent answer scoring and actual HTTP timing. Larger retrieval and shared storage become useful if the workload grows. Those items are future scope, not completed features.

### What this demonstrates

Implemented value, limits and prioritized future work without invented ROI.

### Visual to highlight

Protect shared data first, then evaluate on independent live workloads.

### Simple terminology

Held-out evaluation uses examples that did not guide the system's tuning or training.

### Transition

Finish with the exact demonstration sequence and access links.

### Potential judge question

What would make the evidence stronger? A controlled live A/B evaluation with independent correctness scoring and complete cost accounting.

### Sources

- project_analysis/SECURITY_AND_LIMITATIONS.md
- project_analysis/FEATURE_INVENTORY.md
- docs/VALIDATION.md

## Slide 20: Watch the pathway change with the question

### What to say

For a short demonstration, start with the France fact, then the leave-policy question, the compound-growth calculation and the conflicting refund case. Watch how the component sequence changes. Keep the offline badge visible when using simulation, and show the explicit skipped-verifier state. The repository QR code leads to the source. The application QR code leads to the documented frontend, whose backend can take time to respond. If it is unavailable, the local setup remains ready for a reproducible recording. Thank you for reviewing NeuroRoute. I welcome questions about the routing rules, data boundaries, benchmark interpretation or the next controlled evaluation. The appendix provides the detailed evidence for those questions.

### What this demonstrates

A concise demonstration handoff and functional access links.

### Visual to highlight

The four-scenario sequence and the two verified-destination QR codes.

### Simple terminology

Provenance tells the viewer whether an answer came from a provider, built-in engine or cache.

### Transition

Use the technical appendix when a judge asks for implementation or numerical detail.

### Potential judge question

Can a viewer reproduce the examples? Yes, using the documented local simulation setup and exact prompts.

### Sources

- project_analysis/DEMO_RUNBOOK.md
- https://neuroroute-virid.vercel.app
- https://github.com/Devam9999/neuroroute

## Slide 21: A01  Bounded routing and adaptation

### What to say

The algorithm receives a query and request settings. It constructs context, checks cache, estimates an initial route and applies available learned decisions. Supported math runs before the selected model path. The loop then tests confidence, ambiguity and schema validity. It upgrades only when a weaker route remains, the hop limit permits it and projected caps allow it. Policy adaptation uses a recent twenty-event window and a 0.2 moving-average coefficient after at least five events. The optional classifier uses 261 features. Prediction requires at least fifty training samples and maximum class probability of 0.7. Its test fixture contains synthetic route patterns, so test success is not independent real-world classification accuracy.

### What this demonstrates

Actual pseudocode, constraints and optional classifier details.

### Visual to highlight

Separate category promotion from the global confidence gate.

### Simple terminology

Logistic regression is a small supervised classifier that predicts class probabilities from features.

### Transition

The next appendix connects those responses to the API and storage model.

### Potential judge question

What is the computational complexity? Retrieval and similarity cache scan their local collections. Model network calls dominate live elapsed time, and no distributed-load bound was measured.

### Sources

- backend/router.py
- backend/policy.py
- backend/learned_router.py
- backend/rag.py
- backend/database.py

## Slide 22: A02  API contracts and local state

### What to say

The public request field is budget_preference, bounded between zero and one. Route values are fast, moderate and high_risk. Execution mode can be live, simulated or mixed. The response includes the answer, confidence, steps, sources, tools and comparison basis. Infer and infer-stream share the generator. Telemetry and trace lookup read persisted payloads. Policy, feedback and session tables store state that can affect future requests. The database has logical trace and category references but does not declare foreign keys for them. No end-user ownership boundary protects these rows. An API consumer should use the implemented schemas rather than the older plan's names or directory structure.

### What this demonstrates

Actual request/response fields and the nine application tables.

### Visual to highlight

The route/mode contract and logical data relationships.

### Simple terminology

A schema defines the fields and validation rules of a request or response.

### Transition

The detailed result table preserves both modeled and observed durations.

### Potential judge question

Does SQLite automatically enforce trace ownership? No. That would require application authorization and an identity model.

### Sources

- backend/schemas.py
- frontend/src/types/neuroroute.ts
- backend/main.py
- backend/database.py: init_db

## Slide 23: A03  Reported time differs from HTTP time

### What to say

Each row comes from one saved local simulated request. For example, the math response accounts for 692 tokens and reports 634.8 milliseconds, while the timed HTTP call took 527.81 milliseconds. Simulation sleeps are capped, and system node timings use constants, so these numbers intentionally have different meanings. The cache row reports zero model tokens and 2.4 modeled milliseconds, while actual HTTP elapsed time was 41.11 milliseconds. These single observations are not percentiles or repeated performance estimates. The benchmark's alternative measured mode also forces simulated generation. The table preserves exact values so judges can inspect the accounting without treating it as a provider speed or billing experiment.

### What this demonstrates

Exact representative tokens, modeled metrics and independently timed local HTTP requests.

### Visual to highlight

The side-by-side durations use different definitions and must not be conflated.

### Simple terminology

Wall time is the elapsed time between sending the request and receiving the response.

### Transition

The AI checklist maps those facts to the official presentation requirements.

### Potential judge question

Why does the API time sometimes exceed real wall time? It reports simulated component timing rather than a stopwatch around the HTTP request.

### Sources

- project_analysis/evidence/runtime.json
- presentation/assets/evidence.json: samples
- backend/llm_client.py: _simulate

## Slide 24: A04  AI checklist and evidence status

### What to say

The checklist identifies external Gemini configuration, the five fictional files and the authored evaluation cases. Language-model fine-tuning does not apply because none was performed. Local GPU and VRAM allocation also do not apply to the validated CPU and external-API setup. The optional classifier exists, but no representative training-duration result was saved. Cache embeddings may use an external embedding call or a deterministic hash fallback; document retrieval remains lexical, with no vector database. Representative token and latency evidence appears in the previous appendix. Multimodal input is absent. Identity placeholders still require the participant's registered name and project identifier or authorized email substitute. The public pages did not independently confirm that substitute policy.

### What this demonstrates

Complete official AI checklist coverage with honest applicability labels.

### Visual to highlight

No LLM fine-tuning, no local GPU requirement and no measured classifier training-time claim.

### Simple terminology

Not applicable means the implementation does not use that component, rather than that it failed a test.

### Transition

Close the appendix with sources and third-party disclosures.

### Potential judge question

Does checklist coverage mean every item is implemented? No. It explicitly separates verified, untested, unknown and not-applicable entries.

### Sources

- https://snh.hiringspectov.com/submission/format/
- backend/config.py
- backend/llm_client.py: embed_text
- backend/learned_router.py
- project_analysis/HACKATHON_REQUIREMENTS.md
- Configured primary defaults: gemini-3.5-flash-lite (fast/verifier), gemini-3.5-flash (moderate/complex). Optional cache embedding API: text-embedding-004, with deterministic hash fallback. Availability not validated with a live call.

## Slide 25: A05  Sources and acknowledgments

### What to say

The engineering statements trace to the repository modules and the saved post-development validation evidence. Official challenge and format pages supply the competition context. The screenshots come from the real local interface in simulated mode, with crops limited to unused space. Original diagrams use editable PowerPoint shapes. Numerical charts use saved values and remain editable. The project uses external libraries and model services under their own terms. The existing project disclosure says AI coding assistants helped write and review code and documentation. The participant remains responsible for understanding and explaining the implementation. No research paper, dataset license, customer outcome or open-source project license has been invented for this presentation.

### What this demonstrates

Traceable implementation, evidence and third-party/AI-use disclosures.

### Visual to highlight

Repository source, saved validation data and official format references.

### Simple terminology

Source provenance identifies where a statement or visual came from.

### Transition

Return to the closing slide or the live application for discussion.

### Potential judge question

Who is responsible for the implementation? Devam, the participant named by the owner, with third-party and AI assistance disclosed.

### Sources

- README.md: Author and acknowledgments
- https://github.com/Devam9999/neuroroute
- https://snh.hiringspectov.com/tracks/ai/
- https://snh.hiringspectov.com/submission/format/
- https://snh.hiringspectov.com/rules/
