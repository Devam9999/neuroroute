# Presentation asset provenance

All application screens are genuine local production-build captures in simulated mode. Cropping removes unused margins and preserves pixels/aspect ratio. No screenshot result was replaced or fabricated. Public-safe inputs contain synthetic demo questions only. The deck uses four distinct application screenshots; the package also provides the remaining prepared captures for later video work.

| Prepared asset | Original repository source | Crop (left, top, right, bottom) | Used on slides |
|---|---|---|---|
| assets/01-dashboard.png | docs/assets/screenshots/01-dashboard.png | [400, 0, 1520, 980] | 6 |
| assets/02-fast.png | docs/assets/screenshots/02-fast.png | [400, 55, 1520, 935] | Supporting asset only |
| assets/03-retrieval.png | docs/assets/screenshots/03-retrieval.png | [400, 60, 1520, 885] | 14 |
| assets/04-calculator.png | docs/assets/screenshots/04-calculator.png | [400, 65, 1520, 920] | 14 |
| assets/05-escalation.png | docs/assets/screenshots/05-escalation.png | [400, 12, 1520, 985] | 13 |
| assets/06-engineer.png | docs/assets/screenshots/06-engineer.png | [400, 0, 1520, 1000] | Supporting asset only |
| assets/07-repeat.png | docs/assets/screenshots/07-repeat.png | [400, 50, 1520, 950] | Supporting asset only |
| assets/08-benchmark.png | docs/assets/screenshots/08-benchmark.png | [400, 510, 1520, 1080] | Supporting asset only |
| assets/09-documents.png | docs/assets/screenshots/09-documents.png | [400, 0, 1520, 1000] | Supporting asset only |
| assets/10-mobile.png | docs/assets/screenshots/10-mobile.png | Original dimensions | Supporting asset only |

The prepared repeat screenshot is not used as proof of a cache hit: visual review did not show a definitive hit badge. Exact caching remains supported by the saved API result and tests, not that image. This distinction is preserved rather than fabricating a replacement badge.

## Native diagrams and charts

Native editable shapes illustrate the cover computational pathways, problem, stakeholders, route lanes, system architecture, request workflow, data flow and deployment. The quantitative charts on slides 17 and 23 are native editable PowerPoint charts with embedded worksheets. Backing worksheets include a Source note below plotted data. Values come from assets/evidence.json, copied from saved post-development validation. No new benchmark was run or original values changed.

The cover artwork is an original native vector composition in the application's emerald/sky/violet palette. The supporting wordmark.svg is the original documentation wordmark created for this project. No stock photos or external decorative artwork are used.

## QR codes

- assets/qr-repository.png encodes https://github.com/Devam9999/neuroroute.
- assets/qr-live-demo.png encodes https://neuroroute-virid.vercel.app.

Both are generated from the exact URLs, with high error correction and whitespace, and are decoded again during validation. Links are also clickable text/images in the deck. Destination content can change after validation.

## Numerical and technical sources

- assets/evidence.json: benchmark modes, exact sample tokens/timing/cost, source commit and test counts.
- assets/validation-data.json: public numerical export from the preceding validation.
- content.json: every slide's speech, cue, technical explanation, source references and transition.
- Repository implementation: backend/{router,estimator,rag,sandbox,llm_client,policy,learned_router,database,schemas,main,pricing,benchmark}.py and frontend source/config.
- Official context: https://snh.hiringspectov.com/tracks/ai/, /submission/format/, /submission/ and /rules/.

Original captures and data remain unchanged outside presentation/. Generated native diagrams explain the implementation, not a claimed live graph optimizer. The notes distinguish configured model IDs, mocked provider tests and local simulation from actual external execution.
