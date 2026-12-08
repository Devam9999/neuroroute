"""Write the delivery report and package only public-safe presentation outputs."""
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import hashlib
import json
import re
import subprocess

R=Path(__file__).resolve().parent
ROOT=R.parent
v=json.loads((R/'.build/validation.json').read_text())
meta=json.loads((R/'content.json').read_text(encoding='utf-8'))
initial=(R/'.build/initial-git-status.txt').read_text(encoding='utf-8-sig')
final=subprocess.check_output(['git','status','--short'],cwd=ROOT,text=True)
links=json.loads((R/'.build/public-links.json').read_text(encoding='utf-8-sig')) if (R/'.build/public-links.json').exists() else []
report='''# NeuroRoute presentation validation and completion report

## Deliverable status

**Participant-review draft with two intentional editable identity placeholders on slide 1.** The actual editable PowerPoint, real PowerPoint-exported PDF, rendered slides and supporting documents exist. No audio or demonstration video was generated. Fill the owner's registered name and assigned Project ID or authorized registered-email substitute before submission, then re-export the PDF.

| Item | Result |
|---|---|
| Project | NeuroRoute: Self-Optimizing AI Inference Architecture |
| Participant | Devam, owner-supplied. Full registered name remains unknown |
| Track / challenge | AI / SNH-AI-02, verified repository mapping and official challenge page. Participant registration receipt not inspected |
| Main / appendix / total | 20 / 5 / **25 slides** |
| Format | 16:9 widescreen, native editable content |
| Final PPTX | NeuroRoute_Master_Presentation.pptx |
| Final PDF | NeuroRoute_Master_Presentation.pdf, **25 pages** |
| Package | NeuroRoute_Presentation_Package.zip |
| Contact sheet | NeuroRoute_Slide_Contact_Sheet.png |
| Rendered slides | rendered/slide_01.png through slide_25.png, **1920×1080** |
| Notes | Native notes on all 25 slides plus NeuroRoute_Speaker_Notes.md |
| Full speech | NeuroRoute_Complete_Presentation_Speech.md, about 2,620 spoken words, about 20 minutes at 130 words/minute |
| Short video plan | NeuroRoute_Demo_Video_Script.md, nine scenes totaling **4:50** |
| Judge preparation | NeuroRoute_Judge_Questions.md, **40 questions and answers** |
| Source / build guide | build_presentation.js, content.json, finalize_package.py, render_powerpoint.ps1, BUILD_GUIDE.md and package.json |

## Official format coverage

Re-read the official [presentation format](https://snh.hiringspectov.com/submission/format/), [submission page](https://snh.hiringspectov.com/submission/) and [rules](https://snh.hiringspectov.com/rules/) on 8 December 2026. No mandatory downloadable template or fixed slide count was stated on those pages. The deck uses the requested custom design.

| Official section | Deck coverage |
|---|---|
| Basic information | Slide 1; name and Project ID/email remain editable owner fields |
| Problem and context | Slides 2–4: problem, intended users and challenge mapping |
| Solution overview | Slides 5–7: component lanes, working interface and features |
| AI approach | Slides 8–18: orchestration, algorithms, data, security, validation and model integration |
| Impact and demo summary | Slides 19–20: implemented value, limits, roadmap and demo sequence |
| AI technical checklist after the five sections | Slide 24, with detail in slides 11, 12, 21 and 23 |

Configured model names/provider, fictional data, fine-tuning status, training-time gap, representative token/time samples, GPU/VRAM applicability, cache embeddings, absence of vector DB, lexical RAG and text-only scope are covered. No LLM fine-tuning, local GPU allocation or measured classifier training duration is invented. The public five-minute demo cap informs the separate 4:50 storyboard, not the full technical presentation duration.

The user reports an organizer-email extension to 8 December EOD and permission to use registered email in place of missing IDs. The actual email and participant address were not supplied. Public pages still show the earlier date, so the organizer communication should remain with the participant rather than being fabricated in the deck.

## Visual design and genuine assets

Dark product/innovation/demo slides use the application's zinc, emerald, sky and violet palette. Light technical/results slides use navy text, restrained grids and readable charts. Arial is the common authored font. Body titles are 31.5 pt, the cover title is 54 pt, main body text generally 18–24 pt, and appendix table/detail labels are smaller. Source footers are 9.5 pt. Cover identity fields remain editable. Native slide numbers appear once on body slides; the cover has none.

Four distinct genuine application captures appear in the deck: dashboard on slide 6, refund escalation on slide 13, calculator and leave-policy retrieval on slide 14. All come from local production-build screenshots in simulated mode. Cropping preserves aspect ratio and leaves mode/verification context visible. Ten prepared captures are packaged for later use, with their original paths and crop rectangles in ASSET_INDEX.md.

The original repeat-query capture did not visibly establish a cache hit. Review removed it from the deck's cache claim and used a verified policy-citation screen instead. Exact-cache functionality remains supported by saved API output/tests. No badge or result was fabricated.

Four primary technical diagrams use editable shapes: system architecture (8), request workflow (9), document/data flow (12), deployment (18). Other native illustrations include the cover computation paths, conceptual fixed pipeline, stakeholder map and route lanes. The API/data appendix is a native table. No architecture screenshot is substituted for the editable diagrams.

Two native editable charts appear on slides 17 and 23, backed by embedded Excel worksheets with readable headers and an explicit Source note outside the plotted range. Six native tables support comparison, storage, methodology, API contracts, results and the AI checklist. The deck is not a sequence of flattened slide images.

## Numerical accuracy and evidence boundaries

| Claim | Evidence and correct interpretation |
|---|---|
| 92 backend tests passed | Saved existing-suite result from post-development validation. Not rerun merely to build slides |
| Build / TypeScript passed | Saved production build/typecheck. Standalone lint remains unconfigured |
| 21/21 benchmark checks | Authored substring/citation/tool/routing conditions. Not general factual accuracy |
| 24.45% cost reduction | Default simulated benchmark: $0.00437961 adaptive vs $0.00579726 fixed, approximate price table |
| 15.96% latency reduction | Modeled summed step average 562.60 vs 669.40 ms, not production HTTP timing |
| Representative local timing | One simulated HTTP observation each: fast 177.42, RAG 449.29, math 527.81, escalation 895.67 and cache 41.11 ms |
| Compound example | 10000×(1+8/100)^5 = 14693.280768, matching saved calculator output |
| Corpus | Five fictional files, 4,448 bytes and 11 chunks, from the saved document endpoint |

Both benchmark modes force simulation. Escalated cases can cost more than the fixed comparator. The optional router uses 261 features and trace-route labels; synthetic fixture success is not held-out real-world routing accuracy. Live provider failure/retry behavior is covered by mocks. No fresh paid API call, provider bill, general accuracy study, customer adoption, revenue, ROI or productivity result is claimed.

## Actual file, layout and editability checks

- Generated PPTX opens successfully in installed **Microsoft PowerPoint 16.0**.
- PowerPoint exported the PDF and all **25 PNGs at 1920×1080**.
- Rendered and inspected every slide at presentation size, plus the deck contact sheet. After corrections, rendered the final deck again.
- Opened and rendered all **25 actual PDF pages** using PDFium; inspected the resulting PDF contact sheet and representative full-size pages. PDF text includes the cost claim and its caveats. Ten PDF annotations preserve supported links.
- PPTX ZIP integrity and all XML/relation parts parse. No negative shape dimensions remain.
- **25 native notes bodies** contain narration, demonstration purpose, visual cue, terminology, sources, transition and potential judge question. Notes use bold headings, native bullets and spacing before Sources.
- **2 native charts, 6 native tables**, plus editable shape/text objects. Embedded chart values match the numerical source, with a millidollar conversion for the cost chart.
- PowerPoint text bounding-box checks report **zero remaining text overflow candidates**.
- QR image decoding returns the exact repository and live-frontend URLs. The closing slide also contains clickable links.
- Source diagrams, metadata, charts and caveats match inspected implementation. No navigation/GPS, arbitrary DAG optimizer, reinforcement learning, neural training or production-security claim was introduced.
- Audience-facing slide text contains no internal task labels or unrelated project names.
- Secret-pattern inspection of authored slide text finds no private key block, recognizable API/access token or machine-specific private path. Captures show synthetic demo prompts only. The package excludes .env, private databases, installed dependencies and temporary build data.

### Corrections made during the genuine review cycle

1. Fixed negative connector dimensions so the draft opens correctly in PowerPoint.
2. Enlarged six short text boxes that PowerPoint reported as too small.
3. Routed similarity-cache connection after estimation/policy, matching source order.
4. Widened the token header column and right-aligned comparable result numbers.
5. Replaced an unproven cache-hit visual with a genuine policy retrieval visual.
6. Clarified the compound-growth rate as 8 in percentage units and named final amount A.
7. Corrected context-before-exact-cache ordering in the pseudocode and talk.
8. Added native formatted notes and explicit source rows/fonts to chart workbooks.

No unresolved layout defect or PDF conversion blocker remains. Identity completion is still required. No presentation application source code or owner records were changed to obtain a successful result.

## Identity and readiness

Intentional placeholders occur only on slide 1: **Full registered name: [owner to complete]** and **Project ID / registered email: [owner to complete]**. Slide 24 reminds the owner to confirm the registration record. University, academic program, registration ID and registered email are unknown and were not invented. Optional university/program fields are omitted from the deck.

The presentation and supporting assets are ready for participant review and subsequent automated video production. Before title-slide recording/submission, fill the identity fields and re-export. The later video task should measure actual synthesized narration duration, retain simulation labels and use live browser recordings of the documented safe scenarios. No actual audio/video was generated here, and no content was published or submitted.

## Public destination checks

'''
for item in links:report+='- '+item['url']+': '+str(item.get('status',item.get('error','not recorded')))+'\n'
report+='''
These are read-only URL checks, not actual public inference tests. Prior backend health observations showed an initial timeout followed by HTTP 200, with live configured but no external model invocation. Hosting account plan and uptime were not audited.

## Project preservation and Git state

Branch remains main at commit 0467b03bfbb5de2cbc215874ebbd78c44d65f0aa. All 76 previously inventoried tracked files other than the already-authorized README retain their original hashes. This task did not edit README or the preceding analysis documents. The pre-existing empty untracked a.ipynb remains untouched. No database/schema/hosting/remote changes, application changes, commits, pushes, deployment or submission occurred.

Initial Git status:

```text
'''+initial.strip()+'''
```

Final Git status:

```text
'''+final.strip()+'''
```

The only new task directory is presentation/. Its .build dependencies, intermediate files and local validation evidence are excluded from the public ZIP. All required deliverable files, prepared assets and source scripts are included. The generated files remain uncommitted.

## Slide-level source map

'''
for i,m in enumerate(meta,1):report+=f"- {i:02d}, {m['title']}: "+'; '.join(m['sources'])+'\n'
(R/'PRESENTATION_VALIDATION.md').write_text(report,encoding='utf-8')

files=[p for p in R.rglob('*') if p.is_file() and '.build' not in p.relative_to(R).parts and 'node_modules' not in p.relative_to(R).parts and p.suffix not in {'.zip','.pyc'} and '__pycache__' not in p.relative_to(R).parts and p.name!='.gitignore']
scan=[]
for p in files:
    if p.suffix not in {'.md','.json','.js','.ps1','.py','.svg'}:continue
    t=p.read_text(encoding='utf-8')
    for pattern in [r'AIza[0-9A-Za-z_-]{30,}',r'gh[pousr]_[A-Za-z0-9]{20,}',r'sk-(?:proj-)?[A-Za-z0-9_-]{30,}']:
        if re.search(pattern,t):scan.append(p.name)
assert not scan,scan
out=R/'NeuroRoute_Presentation_Package.zip'
with ZipFile(out,'w',ZIP_DEFLATED) as z:
    for p in files:z.write(p,Path('NeuroRoute_Presentation')/p.relative_to(R))
with ZipFile(out) as z:
    assert z.testzip() is None
    assert not any('/.build/' in n or n.endswith('.env') or n.endswith('.db') for n in z.namelist())
hashes={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in [R/'NeuroRoute_Master_Presentation.pptx',R/'NeuroRoute_Master_Presentation.pdf',out]}
(R/'.build/delivery-hashes.json').write_text(json.dumps(hashes,indent=2))
print(json.dumps({'package_files':len(files),'zip_bytes':out.stat().st_size,'pptx_bytes':(R/'NeuroRoute_Master_Presentation.pptx').stat().st_size,'pdf_bytes':(R/'NeuroRoute_Master_Presentation.pdf').stat().st_size,'secret_pattern_findings':scan},indent=2))
