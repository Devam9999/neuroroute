"""Write the completion report from actual final validation receipts."""
import json
from pathlib import Path
P=Path(__file__).resolve().parent
def main():
    v=json.loads((P/'rendered/validation.json').read_text());p=json.loads((P/'rendered/preservation.json').read_text());t=json.loads((P/'rendered/timeline.json').read_text());l=json.loads((P/'rendered/loudness.json').read_text())
    rows=[('Project','NeuroRoute: Self-Optimizing AI Inference Architecture'),('Participant','Devam, owner supplied; full registered name unavailable'),('Track / challenge','AI / SNH-AI-02 repository mapping and official challenge verified; participant registration receipt not inspected'),('MP4','[NeuroRoute_Demo_Video.mp4](NeuroRoute_Demo_Video.mp4)'),('Measured duration',f"{v['duration_seconds']:.2f} seconds — **4:50**, below five minutes"),('Resolution / frame rate',f"{v['width']}×{v['height']} / {v['fps']:.0f} FPS; {v['frame_count']} frames"),('Video',f"{v['video_codec'].upper()}, High profile, {v['pixel_format']}, 16:9, MP4 faststart"),('Audio',f"{v['audio_codec'].upper()} LC, 48 kHz mono; target 160 kb/s"),('Actual size',f"{v['size_bytes']:,} bytes / {v['size_bytes']/1e6:.2f} MB / {v['size_MiB']:.2f} MiB"),('Narration','Free Edge neural TTS 7.4.2, **en-IN-PrabhatNeural**, service metadata Male / en-IN'),('Voice settings','Native rate +4%, default pitch and volume; no time stretching, voice cloning or music'),('Loudness / PCM peak',f"Measured input integrated {l['input_i']} LUFS; WAV peak {v['audio_peak_dbfs']:.2f} dBFS; {v['clipped_samples']} clipped samples"),('Actual decoded AAC',f"Peak {v['decoded_aac_peak_dbfs']:.2f} dBFS; {v['decoded_aac_clipped_samples']} clipped samples"),('Scene count','9'),('Master slides used','1 (video-only title variant), 2, 4, 5, 8, 10, 17, 19, 20'),('Genuine browser duration',f"{v['browser_seconds']:.2f} seconds / {100*v['browser_seconds']/v['duration_seconds']:.2f}% of the final timeline"),('Footage source','Actual unchanged local Next.js production frontend + isolated FastAPI backend; FORCE_SIMULATION=1; no deployment inference or live provider success claimed'),('Subtitles',f"{v['subtitle_count']} punctuated English captions; burned in and supplied as SRT"),('Subtitle timing','Actual neural word offsets + measured scene positions; ordered, nonoverlapping, within video duration; no manual approximate line timing'),('Full video/audio decode',f"Successful FFmpeg full-stream decode, exit {v['full_decode_exit_code']}; no reported corrupt frames or audio decode errors"),('Blank-scene check',f"{len(v['sampled_blank_seconds'])} unintended blank sampled seconds; brief intentional fades excluded"),('Visual review',f"Contact sheet and representative frames inspected across all nine scenes; {len(v['representative_frames'])} extracted checkpoints"),('Subjective listening','Unavailable to agent. Participant must review voice naturalness and pronunciation before approval/upload'),('Thumbnail','[NeuroRoute_Thumbnail.png](NeuroRoute_Thumbnail.png), verified 1280×720'),('Upload copy','[YOUTUBE_UPLOAD_DETAILS.md](YOUTUBE_UPLOAD_DETAILS.md)'),('Submission copy','[HACKATHON_SUBMISSION_CONTENT.md](HACKATHON_SUBMISSION_CONTENT.md)'),('Integrity',f"Final MP4 SHA-256: `{v['sha256']}`")]
    text='# NeuroRoute video validation and completion report\n\n**Actual video production completed; participant review and manual submission remain.** Measurements below refer to the final MP4. Produced 8 December 2026, Asia/Kolkata.\n\n| Item | Observed result |\n|---|---|\n'+'\n'.join(f'| {a} | {b} |' for a,b in rows)
    text+='''

## Implemented project and evidence

The video explains adaptive text inference: complexity/risk estimation, budget preference, fast/moderate/high_risk component sequences, local policy retrieval, restricted AST arithmetic, confidence gating and bounded escalation. The architecture diagram shows Next.js → FastAPI, local Markdown, SQLite, tool interpreter and optional provider integration. It is not a navigation/maps application, an arbitrary graph generator, or an LLM-training result.

Actual stack: Next.js 15.5.29, React 19, TypeScript, Tailwind CSS, Python, FastAPI, Pydantic v2, Uvicorn and standard SQLite. Retrieval uses TF-IDF/cosine and lexical overlap; confidence is heuristic. Live GenAI integration is optional; recorded requests use the built-in engine. The current UI and actual flat backend files were inspected rather than assuming the original planned directory structure was implemented.

## Genuine scenarios

| Scenario | Genuine result / evidence |
|---|---|
| France capital | `fast`; Paris; confidence 0.89; recordings/fast.json and .sse |
| Leave carryover | `moderate`; up to five unused days into next Q1; leave_policy.md citation and expanded snippet |
| Compound growth | `high_risk`; `10000 * (1 + 8/100) ** 5 = 14693.280768`; displayed ₹14,693.28; offline verifier explicitly skipped |
| Refund conflict | `moderate → high_risk`; first confidence 0.62 below 0.75; final 0.70 remains uncertain; source does not cover faulty-product condition |
| Invalid schema | Actual Engineer editor receives `{ invalid json }`; actual UI rejects it with “Invalid JSON syntax in schema editor.” |
| Benchmark | Actual UI action completes 21-case simulated suite; saved JSON and recorded table |

Captures are 1920×1080 Playwright WebM from clean contexts without bookmarks or private accounts. The recording proxy routes to the actual isolated backend, without response mocking. No DOM content or returned result was altered. The final edit crops the central application area and scales it for readable evidence; scrolling, short holds and transitions are editorial, not benchmark measurements. Raw takes and completed API responses remain available.

## Results, charts and limitations

The original master chart and fresh recorded benchmark agree: 21 authored cases, adaptive modeled cost $0.00437961 versus $0.00579726 fixed-heavy, **24.45% lower modeled cost**; mean modeled latency 562.60 versus 669.40 ms, **15.96% lower**. The 21/21 checks assert authored routing/evidence invariants, not general factual accuracy. Both benchmark modes force simulation. Some escalation cases cost more than the comparator. No live-provider performance, adoption, user study or commercial savings is established.

The narration references prior Task 01 verification: **92 backend tests passed**, frontend build and TypeScript checks passed. Application tests were not rerun for Task 03 because no application source changed. Video tooling was exercised on actual captures, caption generation, encoding and decoding, with assert-based boundary, duration, metadata and evidence checks.

Meaningful limits remain visible/spoken: text-only input, small fictional corpus, uncalibrated confidence, skipped independent offline verification and public-access boundaries needing production work. No private records or keys appear in the inspected representative frames. The title retains owner-supplied Devam and omits unknown private registration placeholders only in the video variant; the original presentation is unchanged.

## Audio and visual review

Two male neural samples were generated: Indian English Prabhat and US English Guy. Prabhat was selected for the requested locale and verified service gender metadata. No subjective hearing/listening capability was available; naturalness and technical pronunciation must receive the participant's final listening review. Successful synthesis/decoding is not claimed as proof of human-like delivery.

Speech is generated per scene, then placed on the measured final timeline with a 0.35-second lead. Source punctuation is restored by exact normalized-character alignment to actual word-boundary events. Audio is normalized without speech acceleration or background music. Longer silence intervals in rendered/validation.json are deliberate reading/transition holds, including the opening title; none exceed five seconds.

The contact sheet and representative output frames were inspected for title/Devam identity, source-mode labels, genuine query/result visibility, calculator expression, citation panel, escalation, invalid JSON, benchmark qualifiers, architecture, charts, closing links and readable subtitles. Both closing QR codes were decoded successfully from the final MP4 at 281 seconds; see rendered/qr_validation.json. Native master visuals retain their design. The opening uses a very slow 0.8% camera move, short fades separate scenes, and master slide pairs dissolve. No prior-project content is present.

## Rules and participant information

Official sources inspected: [submission](https://snh.hiringspectov.com/submission/), [format](https://snh.hiringspectov.com/submission/format/), [rules](https://snh.hiringspectov.com/rules/) and [AI challenge](https://snh.hiringspectov.com/tracks/ai/). The public form caps the demo at five minutes. No explicit policy on synthesized narration/edited footage and no mandatory own-voice/face condition was found in the inspected pages. This is **unresolved rule wording, not official permission**; disclosure is included and the participant must review eligibility.

Full registered name, institution, registration ID, assigned participant Project ID and actual registration receipt were not provided. Devam is owner supplied; do not substitute the workstation owner's name. Repository/challenge mapping is confirmed, but the participant's actual registered selection remains unverified. Unknown fields were not invented or shown as video placeholders.

Public frontend: https://neuroroute-virid.vercel.app — verified in prior analysis; public backend availability can vary. Repository: https://github.com/Devam9999/neuroroute. Local footage is explicitly labeled. The user reports an extension to 8 December 2026 EOD; the actual organizer email was not supplied and public dates differed. Retain that email for final submission review.

## Project preservation

'''
    text+=f"Commit unchanged: `{p['commit']}`. **{p['source_files_compared']} initial hashes match**, including README, backend Python, frontend source and hosting configuration. Git status retains all initial owner/earlier-task changes; only `video/` was added for Task 03.\n\nInitial:\n```text\n{p['initial_git_status'].strip()}\n```\n\nFinal:\n```text\n{p['final_git_status'].strip()}\n```\n"
    text+='''
Only disposable video-local SQLite/doc copies were used. Recording processes PID 17868 (isolated API 8001) and PID 28632 (proxy 3001) were verified and stopped. Preexisting services on ports 8000 and 3000 were left intact. No application functionality/schema/hosting/benchmark changes, Git push, account access, paid service, publication, upload or hackathon submission occurred. Failed temporary takes and redundant assembly intermediates were removed after final verification; useful raw recordings and production evidence remain.

## Remaining participant actions

1. Review the complete MP4 and listen for voice naturalness and technical pronunciation; approve the AI disclosure/rule uncertainty.
2. Confirm registration details and actual track/challenge; complete identity fields in the original master presentation and re-export its PDF.
3. Upload the video and presentation manually, confirm signed-out link access, then complete the official form. Actual sharing links remain explicitly blank in the prepared submission text.

All important files and reproduction instructions are indexed in [ASSET_INDEX.md](ASSET_INDEX.md). Raw technical measurements are in [rendered/validation.json](rendered/validation.json), with decode, loudness, capture provenance and preservation receipts beside the production assets.
'''
    (P/'VIDEO_VALIDATION.md').write_text(text,encoding='utf-8')
    print('Final completion report written')
if __name__=='__main__':main()
