# NeuroRoute judge questions and answers

## 1. What is NeuroRoute?

A text inference router that chooses a fast, document-grounded, or careful processing sequence and exposes the trace.

## 2. What problem does it solve?

Fixed model sequences can spend too much on simple inputs and fail to add checking when answers are uncertain.

## 3. Is it a navigation app?

No. Routes are computational pathways, not geographic roads.

## 4. Who is it for?

AI engineers and internal knowledge assistants; no real customers were verified.

## 5. What is the challenge?

Repository and official AI page map it to SNH-AI-02. The registration record itself still needs owner confirmation.

## 6. Which three paths exist?

fast, moderate with local retrieval, and high_risk with complex generation and a verifier path.

## 7. How is difficulty scored?

Length, domain/risk keywords, numeric patterns and conflicting conditions add fixed weights; budget preference shifts the score.

## 8. Is risk independently modeled?

No. The implementation returns the same adjusted score for risk and complexity.

## 9. What does the budget slider do?

It shifts the initial score and can favor cheaper or stronger paths. It does not optimize a formally calibrated accuracy objective.

## 10. How does RAG work?

Five local files are split into three-line chunks and scored with TF-IDF cosine plus term overlap; selected snippets are supplied as context.

## 11. Which vector database is used?

None. The document index is in memory. Cache embeddings are stored as SQLite BLOBs.

## 12. How is math calculated?

Supported wording translates to an arithmetic expression, evaluated by a restricted AST interpreter.

## 13. Can the tool run arbitrary Python?

No. Imports, file/network access, arbitrary names and attributes are not allowed. It is a math expression tool.

## 14. Is its timeout a hard process limit?

No. Waiting on the thread is timed, but the timeout cannot kill running thread work.

## 15. What triggers escalation?

Confidence below the global threshold, ambiguity signals or schema failure; at most two route upgrades and subject to projected caps.

## 16. Does every answer finish above 75%?

No. Strongest-tier, capped and partial answers can terminate below the threshold. They must remain visibly uncertain.

## 17. Is confidence a probability of truth?

No. The default live method is a heuristic rule; simulated scores are deterministic.

## 18. What does the verifier do?

In live mode it returns a pass/fail assessment and can cause one repair retry. Offline mode is explicitly marked not verified.

## 19. Do you train an LLM?

No. Gemini is an external provider. The local optional trained component is a logistic regression route classifier.

## 20. How is the local classifier trained?

From verified non-cache trace route labels using a 256-value hash vector and five structural features; sklearn and joblib implement fitting/storage.

## 21. What are classifier limitations?

Route labels are not independent correctness labels. Synthetic tests pass, but real-world accuracy was not measured; the accuracy_cv field can contain in-sample accuracy for tiny classes.

## 22. How does self-optimization work?

A recent escalation EMA changes per-category thresholds and can promote the starting route; feedback also adjusts it.

## 23. How does cache work?

Exact versioned request keys and TTL first; eligible similar queries can use vector similarity with category/budget/number guards.

## 24. Are cache hits free?

The response reports zero model tokens/cost, but HTTP, database and embedding work can still consume resources. This is not zero total infrastructure cost.

## 25. What data is supplied?

Five fictional company documents, hand-written offline facts, and 21 benchmark questions. No public training dataset was found.

## 26. What was tested?

92 backend tests passed; production Next build and TypeScript passed; local HTTP and separate browser smoke checks were collected.

## 27. What does 100% benchmark accuracy mean?

All 21 built-in checks passed. These checks do not independently evaluate all answer facts or prove general model accuracy.

## 28. What savings were reproduced?

24.45% modeled cost and 15.96% modeled latency savings in the default suite; forced-heavy simulated mode gave 28.08% and 18.72%. These are not provider bills or production timing.

## 29. Is the measured benchmark live?

No. Its adaptive and forced-heavy generations both force simulation. It runs both simulated paths.

## 30. How are tokens and latency counted?

Provider usage is used when available; simulation estimates them deterministically. Total latency sums steps and differs from HTTP wall time.

## 31. How does the frontend reach the API?

Via same-origin /backend requests rewritten by Next using server-side API_URL.

## 32. Does streaming show provider tokens immediately?

No. Completed steps stream during processing; answer chunks are emitted after constructing the final answer.

## 33. What database is used?

Local SQLite with nine application tables for traces, policies, feedback, sessions, cache, model health and benchmarks.

## 34. Is user authentication implemented?

No end-user login. Some admin actions use an optional header key; uploads and telemetry are public in this implementation.

## 35. What should be secured first?

Protect knowledge writes and stored traces, require admin configuration and apply trusted-proxy rate-limit identity.

## 36. Is the app deployed?

The documented Vercel frontend and GitHub returned HTTP 200. Backend health initially timed out then returned 200 with live configured. No public live inference call was made. Local validation worked.

## 37. How would it scale?

SQLite writes, unbounded history and linear cache/retrieval scans are limits. Distributed storage, authentication and larger retrieval are future work, not present capabilities.

## 38. What is new here?

The integrated observable component routing, confidence gates, exact math and adaptive category policy; not a newly trained language model.

## 39. Was AI assistance used?

The existing README discloses AI coding assistants. The participant must understand and explain the code; this documentation preserves that disclosure.

## 40. What is the next experiment?

A controlled real-provider A/B workload with independent correctness scoring, actual HTTP timings, cost verification and held-out route evaluation.

Sources: repository modules referenced in the deck notes, saved data in assets/evidence.json and the analysis evidence cited there. No answer implies a live provider experiment or verified participant record where none exists.
