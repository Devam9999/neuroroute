# NeuroRoute video asset index

The primary deliverable is [NeuroRoute_Demo_Video.mp4](NeuroRoute_Demo_Video.mp4). It is an actual assembled video, not a storyboard. See [VIDEO_VALIDATION.md](VIDEO_VALIDATION.md) for final measurements and remaining participant review.

| Asset | Purpose / provenance |
|---|---|
| NeuroRoute_Demo_Video.mp4 | Final H.264/AAC video with burned-in English subtitles |
| NeuroRoute_Narration.wav | Final 48 kHz mono normalized neural narration, including scene pauses |
| NeuroRoute_Subtitles.srt | Sidecar captions from actual Edge word-boundary timestamps, aligned to the final timeline |
| NeuroRoute_Video_Script.md | Scene timings, exact narration, demonstrations and claim sources |
| NeuroRoute_Thumbnail.png | 1280×720 original master-derived thumbnail |
| YOUTUBE_UPLOAD_DETAILS.md | Title, concise/detailed descriptions, tags, visibility guidance and disclosure |
| HACKATHON_SUBMISSION_CONTENT.md | Ready-to-copy project text; actual sharing links and private registration fields remain participant tasks |
| scenes.json | Nine scene definitions and verified narration |
| rendered/scene-*.mp4 | Cached individual scene renders for targeted replacement; no duplicate complete videos |
| rendered/timeline.json | Actual final scene allocations and offsets; authoritative over draft scene durations |
| assets/title.png | Video-only variant of master slide 1; unknown registration placeholders omitted, AI disclosure added; original deck unchanged |
| assets/slide_*.png | Exact copied master renders: 2, 4, 5, 8, 10, 17, 19, 20 |
| recordings/scene-5.webm | Real browser actions: fast fact, policy retrieval, expanded source snippet |
| recordings/scene-6.webm | Real browser actions: compound growth and Engineer tool evidence |
| recordings/scene-7.webm | Real browser actions: refund escalation, invalid JSON, benchmark |
| recordings/*.sse, *.json | Completed genuine inference responses and simulated benchmark response |
| recordings/scene-*-start.png, *-end.png, *-ui.txt | Capture checkpoints and actual UI text |
| recordings/provenance.json | Footage origin, scenarios, capture/render properties, response trace identifiers |
| audio/voice_metadata.json | Actual service metadata: en-IN-PrabhatNeural, Male, en-IN |
| audio/sample-*.mp3 | Two free male neural test samples; no subjective listening claim |
| audio/scene-*.mp3, *.wav, *.words.json | Native scene speech, decoded scene PCM, actual word offsets; generated specifically for NeuroRoute |
| audio/narration_receipt.json | Measured scene speech durations, selected voice and rate |
| validation_frames/*.png | Representative extracted output frames from all nine scenes |
| validation_frames/contact-sheet.jpg | Visual review contact sheet |
| rendered/validation.json, decode.log | Final measured stream/audio/subtitle values and successful full-decode output |
| rendered/qr_validation.json | Both closing QR links decoded directly from final MP4 |
| rendered/preservation.json | Initial/final Git status and original-source hash comparison |
| .build/ | Disposable local database, copied fictional docs, initial hashes and temporary production receipts; never owner/production state |

## Recording and editing provenance

Capture source: unchanged production Next.js frontend at `127.0.0.1:3000`, viewed through the recording proxy at `127.0.0.1:3001`. The proxy passes `/backend/*` unchanged to the actual isolated FastAPI process at `127.0.0.1:8001`; other requests pass to Next.js. No application responses are mocked. `FORCE_SIMULATION=1` selects the project's genuine built-in engine. SQLite state and copied documents are under `video/.build/`.

Raw browser viewport and recording: 1920×1080. Final edit crops the central 1280×640 region and scales it into a 1920×960 area, with separate provenance and subtitle strips. Native UI scrolling exposes the relevant panels. This improves readability without changing the HTML or values. Pauses, clean cuts, brief fades and master-slide dissolves are editorial; they are not timing measurements.

Presentation sources: original `presentation/NeuroRoute_Master_Presentation.pptx`, PDF and 1920×1080 PowerPoint renders. The title variant only removes unavailable identity placeholders from the video copy. No master slide, source code, hosting configuration, benchmark source or owner database was edited.

Neural speech: free Edge TTS 7.4.2; **en-IN-PrabhatNeural**, male Indian English, native rate **+4%**, default pitch/volume. No post-synthesis time stretching, voice cloning, SAPI or background music. Generic TTS/FFmpeg techniques and installed dependencies from the authorized prior production environment were reused; no prior project content, identity, branding or results were copied.

## Reproduction scripts

- `generate_narration.py`: free network TTS with retries, speech cache and native word boundaries. `--probe` generates voice samples.
- `prepare_assets.py`: copies original master renders, creates video-only title and thumbnail.
- `record_browser.cjs`: actual supported UI interactions; `--scene=5`, `--scene=6` or `--scene=7` permits a targeted retake. Waits for the complete final SSE response before checking the UI.
- `local_proxy.cjs`: streaming pass-through between the existing production frontend and isolated backend.
- `build_video.py`: allocates measured audio, builds captions with source punctuation, normalizes PCM, renders scenes, then assembles the MP4 with faststart.
- `write_report.py`: builds the completion report from final measured receipts.
- `validate_video.py`: full decoding, frame/stream measurements, actual AAC/WAV peak and clipping checks, subtitle ordering, sampled blank detection, extracted frames and contact sheet.
- `requirements-video.txt`: production Python dependencies. Scripts use existing installed libraries and an authorized reused Edge-TTS library directory; install these requirements into `video/.build/tools` if that directory is unavailable. Playwright is reused from `project_analysis/tools/node_modules/playwright`.

After recreating the isolated app runtime, run `python video/prepare_assets.py`, `node video/record_browser.cjs`, `python video/generate_narration.py`, `python video/build_video.py`, and `python video/validate_video.py` from the repository root. Free Edge speech requires network access. FFmpeg comes from imageio-ffmpeg. Recording requires the unchanged production frontend running on port 3000 and the isolated backend on port 8001; the proxy listens on 3001. The isolated task processes were stopped after capture; preexisting owner services were preserved.

The original presentation still needs the participant's registered identity fields completed before PDF submission. Final narration naturalness needs participant listening review; successful synthesis and decoding alone do not prove subjective quality. Nothing has been uploaded, published, pushed or submitted.
