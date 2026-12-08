"""Create public-safe speaker material and the later video production blueprint."""
from pathlib import Path
import json
import re

R=Path(__file__).resolve().parent
ROOT=R.parent
meta=json.loads((R/'content.json').read_text(encoding='utf-8'))
def write(name,text):(R/name).write_text(text.strip()+'\n',encoding='utf-8')

notes='# NeuroRoute speaker notes\n\n25 slides: 20 main and five appendix. Native notes in the editable deck contain the same cues and sources. Identity fields on slide 1 require owner completion. These notes support discussion rather than an official time requirement.\n\n'
speech='# NeuroRoute complete presentation speech\n\nA 15–25 minute technical walkthrough. The script contains approximately 2,600 spoken words, around 20 minutes at 130 words/minute before optional demonstrations or questions. A longer audience discussion changes the duration. Slides 21–25 can remain backup if the jury allows a shorter pitch.\n\nKeep simulation and measurement caveats in the spoken delivery. Use the registered name only after the owner confirms it. The actual title/slide sequence follows the official five-section order and the AI checklist appears in the appendix after those sections.\n\n'
for i,m in enumerate(meta,1):
    notes+=f"## Slide {i:02d}: {m['title']}\n\n### What to say\n\n{m['speech']}\n\n### What this demonstrates\n\n{m['demonstrates']}\n\n### Visual to highlight\n\n{m['highlight']}\n\n### Simple terminology\n\n{m['term']}\n\n### Transition\n\n{m['transition']}\n\n### Potential judge question\n\n{m['question']}\n\n### Sources\n\n"+'\n'.join('- '+x for x in m['sources'])+'\n\n'
    speech+=f"## Slide {i:02d}: {m['title']}\n\n{m['speech']}\n\n**Visual cue:** {m['highlight']}\n\n**Transition:** {m['transition']}\n\n"
write('NeuroRoute_Speaker_Notes.md',notes)
write('NeuroRoute_Complete_Presentation_Speech.md',speech)

scenes=[
 (20,'Introduction',[1],'No app interaction. Display slide 1 after the owner fills the identity fields.','No query','NeuroRoute identity and text-inference purpose.','Hello, I am Devam. NeuroRoute chooses how much computation an AI question needs. It can answer quickly, retrieve a local policy, or use a calculator and stronger reasoning. This demonstration shows the working application and the evidence behind its decisions.','slide_01.png','Fade from title into the problem. Keep identity text readable.'),
 (25,'Problem and solution',[2,5],'Briefly show the fixed-sequence problem, then the three implemented pathways.','No query','Different questions select different component sequences.','A short factual question and a conflicting policy question need different work. Sending both through one fixed sequence can waste effort or miss useful evidence. NeuroRoute estimates difficulty, considers a budget preference, then selects a fast, document-grounded or careful path. The route remains visible with the answer.','slide_02.png; slide_05.png','Use a clean cut between the conceptual comparison and implemented routes.'),
 (25,'Architecture and innovation',[8,10],'Show the component diagram, then move to the actual local browser.','No query','Next proxy, FastAPI, local retrieval/tool/storage and bounded gate.','The browser reaches a FastAPI orchestrator through Next.js. Local documents supply policy context, a restricted math interpreter handles supported calculations, and SQLite stores traces and policy state. The confidence gate can upgrade an uncertain request. These examples run with the built-in engine, and the offline labels stay visible.','slide_08.png; slide_10.png','Dissolve from architecture to a fresh browser capture, not an invented UI animation.'),
 (25,'Fast factual request',[6],'Fresh disposable local DB/cache. Simple view. Click A simple fact, then Ask. Wait for final result and inspect the route.','What is the capital of France?','Answer Paris; fast route.','First, ask the capital of France. NeuroRoute chooses the fast route and returns Paris. The pathway shows the completed processing, while the answer includes its mode and confidence. This is a small factual example from the built-in engine. It does not demonstrate a successful external provider call.','assets/02-fast.png; live local recording','Keep the input and result in the same recording. Pause on fast route.'),
 (35,'Policy retrieval',[12,14],'Click A company-rule question, then Ask. Wait for completion and expand the citation if needed.','How many unused leave days can I carry over to next year?','Moderate route; leave_policy.md; five unused days into Q1.','Next, ask how many unused leave days can carry over. NeuroRoute uses the moderate path and retrieves the fictional company leave policy. The answer cites the local file and reports a five-day carryover into the following first quarter. The useful difference is evidence: the viewer can inspect the document behind the statement. The knowledge base contains five small example documents, not a real employee dataset.','assets/03-retrieval.png; slide_12.png','Move from the route to the source panel without hiding the offline badge.'),
 (40,'Exact supported calculation',[11,14],'Click A money calculation, then Ask. Wait for final answer. Show calculator expression and offline-verifier status.','If I invest ₹10,000 at 8% a year for 5 years, how much will I have?','high_risk; AST expression 10000 * (1 + 8/100) ** 5; result 14693.280768.','For a calculation, use ten thousand rupees at eight percent for five years. The wording translates into a supported compound-growth expression. The AST calculator evaluates it as fourteen thousand six hundred ninety-three point two eight zero seven six eight. The interface provides the expression and a currency explanation. The careful path also has a verifier stage, but this offline run explicitly says the independent live check did not happen. The exact arithmetic evidence and the skipped model check are different facts.','assets/04-calculator.png; slide_11.png','Use a short hold on the expression. Do not imply financial advice or a live verifier pass.'),
 (45,'Conflicting conditions and escalation',[13],'Click A vague question, then Ask. In Engineer view inspect the escalation step and partial answer.','Can I get a refund if I cancelled after the deadline but the product was faulty?','moderate to high_risk; earlier confidence 0.62 below 0.75; final partial confidence 0.70.','Now combine a late cancellation with a faulty product. The system detects conflicting conditions. It starts with document retrieval, then passes the request to the stronger path because the earlier confidence is below the gate. The final response separates the cancellation policy from the condition the documents do not settle. It remains partially answered and recommends confirming with the relevant team. This is the core behavior: add effort when the request is uncertain, but preserve uncertainty when the available evidence is incomplete. Escalation is bounded, so the system eventually returns rather than reasoning indefinitely.','assets/05-escalation.png; slide_13.png','Keep the route upgrade, partial label and not-checked badge visible together.'),
 (40,'Results and limits',[16,17,19],'Show slide 17 and a brief genuine benchmark table. Avoid extra benchmark clicks within its rate limit.','POST /api/benchmark in modeled simulation, already verified','21/21 built-in conditions, 24.45% modeled cost reduction; 92 tests passed.','Validation passed ninety-two backend tests, the frontend production build and TypeScript checking. The twenty-one-case suite passed its built-in checks and showed a twenty-four point four five percent reduction in modeled token cost. Both benchmark modes simulate generation. This is not general factual accuracy or a provider bill. Escalated questions can cost more. The current prototype also needs stronger shared-data access controls and a held-out live evaluation before stronger production claims.','slide_16.png; slide_17.png; slide_19.png; assets/08-benchmark.png','Keep the modeled label on screen for the entire numeric claim.'),
 (35,'Conclusion and access',[20],'Show closing slide and readable QR codes. End at 4:50 with no further mandatory content.','No query','Links to documented frontend and source repository.','NeuroRoute demonstrates an inspectable way to adapt computation to a question. A simple request can stay fast. A policy answer can show its source. A calculation can show exact tool evidence, and a conflicting request can escalate while keeping its limits visible. The source code and documented frontend are linked here. If the public backend is waking, the local simulation provides a reproducible demonstration. Thank you for reviewing the project.','slide_20.png','Hold the final links and QR codes. Fade out within the final two seconds.'),
]
video='''# NeuroRoute demonstration video script

Target: **4:50 (290 seconds)**, below the official five-minute maximum. This is a production blueprint and narration draft, not generated audio or video. Use a natural professional male Indian English neural voice in the later authorized video task. Actual synthesized duration must be measured and adjusted later without cutting the evidence caveats.

Use selected slides and genuine browser recordings instead of trying to narrate all 25 slides. Most of the timeline belongs to the actual application. Source screenshots remain labeled local/simulated. Never manipulate the DOM or hide mode/verifier limitations.

Before recording: use a disposable local database with FORCE_SIMULATION=1, independent query contexts and fresh-cache state for route examples. Do not reset participant/production state. Capture 1920×1080 at 30 fps later. No login is required locally. If the public backend is unavailable, keep the local source label. Streamed steps are completed steps, and answer chunks follow final processing.

'''
elapsed=0
for i,(duration,title,slides,actions,query,expected,narration,assets,transition) in enumerate(scenes,1):
    stamp=lambda t:f'{t//60}:{t%60:02d}'
    video+=f'''## Scene {i:02d}: {title} ({stamp(elapsed)}–{stamp(elapsed+duration)}, {duration}s)

- Selected slides: {', '.join(map(str,slides))}.
- Application screen / user actions: {actions}
- Exact input: `{query}`.
- Expected verified output: {expected}
- Assets: {assets}.
- Transition: {transition}

**Proposed narration**

{narration}

'''
    elapsed+=duration
video+='''## Later production checks

Generate narration and subtitle timings from the same final script. Check actual spoken duration, pronounce NeuroRoute clearly, and retain breathing space during route changes. Keep audio levels consistent and avoid background music masking speech. Recheck the final browser result rather than assuming a future response matches the saved screenshot. The identity placeholders must be replaced before title-slide footage. No audio, subtitle track or demonstration video is produced in this task.
'''
assert elapsed==290
write('NeuroRoute_Demo_Video_Script.md',video)

questions=(ROOT/'project_analysis/JUDGE_QUESTIONS.md').read_text(encoding='utf-8')
questions=questions.replace('# Judge questions and evidence-based answers','# NeuroRoute judge questions and answers')
questions=questions.replace('Sources: SOURCE_EVIDENCE.md, ALGORITHM_AND_DATA_ANALYSIS.md, TESTING_AND_RESULTS.md and evidence/runtime.json.','Sources: repository modules referenced in the deck notes, saved data in assets/evidence.json and the analysis evidence cited there.')
write('NeuroRoute_Judge_Questions.md',questions)

write('package.json',json.dumps({'name':'neuroroute-presentation','private':True,'version':'1.0.0','scripts':{'build':'node build_presentation.js'},'dependencies':{'pptxgenjs':'4.0.1','qrcode':'1.5.4'}},indent=2))
write('BUILD_GUIDE.md','''# Reproduce the editable presentation

The package includes prepared public-safe assets and complete source content. It does not require a backend, database or model credential.

```powershell
cd presentation
npm install
node --check build_presentation.js
node build_presentation.js
python finalize_package.py
powershell -ExecutionPolicy Bypass -File render_powerpoint.ps1
```

Node.js and PptxGenJS 4.0.1 / qrcode 1.5.4 generate the editable deck. The optional finalization step uses Python and lxml to format native notes and add source notes outside chart ranges. PowerPoint 16 is required for the supplied Windows PDF/render script; it opens the deck without a presentation window, exports PDF and creates 25 PNGs. It does not change application files. PDF export is a real PowerPoint export.

For a clean environment install the required free tools before rebuilding. Python helpers use Pillow for asset/contact-sheet preparation, lxml for OOXML, pypdf for PDF checks and OpenCV for QR decoding. The prepared assets make prepare_assets.py optional; it expects the original repository screenshots if recropping is needed.

Edit owner identity fields directly in PowerPoint or in build_presentation.js. Edit content.json to change the talk and speaker cues. Change native chart values in PowerPoint through Edit Data or replace assets/evidence.json and rebuild. Keep the simulation and measurement caveats whenever values are reused.

Building overwrites the generated output in this presentation directory. It does not overwrite the NeuroRoute application or README. The source directory's private .build tooling, installed node_modules, temporary files and databases are intentionally excluded from the ZIP. No paid service or API call is required.
''')

provenance=json.loads((R/'.build/asset-provenance.json').read_text())
index='''# Presentation asset provenance

All application screens are genuine local production-build captures in simulated mode. Cropping removes unused margins and preserves pixels/aspect ratio. No screenshot result was replaced or fabricated. Public-safe inputs contain synthetic demo questions only. The deck uses four distinct application screenshots; the package also provides the remaining prepared captures for later video work.

| Prepared asset | Original repository source | Crop (left, top, right, bottom) | Used on slides |
|---|---|---|---|
'''
used={'01-dashboard.png':'6','03-retrieval.png':'14','04-calculator.png':'14','05-escalation.png':'13'}
for p in provenance:index+=f"| assets/{p['asset']} | {p['source']} | {p['crop_pixels'] or 'Original dimensions'} | {used.get(p['asset'],'Supporting asset only')} |\n"
index+='''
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
'''
write('ASSET_INDEX.md',index)
print(f'Wrote speaker notes, {sum(len(x["speech"].split()) for x in meta)}-word speech, 290-second video blueprint, 40 Q&As, provenance and build guide.')
