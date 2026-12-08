# Hackathon submission content

Participant: Devam ? owner-supplied name. Enter the full registered name from the participant's registration record: **[PARTICIPANT TO COMPLETE]**.
University / registration ID / assigned Project ID: **[PARTICIPANT TO COMPLETE PRIVATELY IN OFFICIAL FORM]**.
Track/challenge mapping: AI / SNH-AI-02, verified against repository and official challenge page. Actual registration receipt was not supplied; confirm the participant's selection.
Project: NeuroRoute: Self-Optimizing AI Inference Architecture.

## Problem statement

A fixed inference pipeline applies similar computation to requests with different needs. Easy factual questions can incur unnecessary work, while policy questions and ambiguous requests need retrieval, tools, or stronger checking.

## Proposed solution

NeuroRoute estimates text-query complexity and risk, uses a budget preference to choose fast, moderate, or high_risk processing, and exposes the selected components, evidence, confidence and cost/time estimates. A bounded confidence gate can escalate uncertain requests. Local document retrieval and a restricted arithmetic interpreter make selected evidence inspectable. Optional live Google GenAI integration falls back to a built-in engine with mode labels.

## Technology

Next.js / React / TypeScript / Tailwind frontend; Python / FastAPI / Pydantic backend; SQLite; local Markdown TF-IDF/cosine and overlap retrieval; restricted AST arithmetic; heuristic confidence; bounded orchestration; optional Google GenAI SDK and optional sklearn router.

## Verified results

Saved 21-case simulated suite: 21/21 built-in invariant checks; 24.45% lower modeled cost and 15.96% lower modeled latency than the fixed-heavy baseline. These are authored checks and modeled comparisons, not general factual accuracy or a controlled live-provider study. Earlier local validation passed 92 backend tests, the frontend build and TypeScript checks.

## Limitations

Text-only; five small fictional knowledge documents; heuristic confidence is not probability-calibrated; offline verifier is skipped; live-provider verification was not exercised with a real key; security and access-control gaps remain before production. Some escalated requests cost more than the baseline.

## Links to copy

Repository: https://github.com/Devam9999/neuroroute
Public frontend: https://neuroroute-virid.vercel.app (backend availability can vary)
Presentation sharing link: **[PASTE PUBLIC-VIEW DRIVE LINK AFTER IDENTITY REVIEW AND PDF EXPORT]**
Video link: **[PASTE PUBLIC OR UNLISTED VIDEO LINK AFTER REVIEW AND MANUAL UPLOAD]**

## Narration and evidence disclosure

The video uses AI-synthesized male narration, Edge neural TTS en-IN-PrabhatNeural, and genuine recordings of the local application in simulation mode. It does not present the narration as Devam's voice or imply live external-model execution. Presentation visuals are reused from the project's master deck. Full registered identity fields were omitted from the video because their values were not supplied.

## Official requirements and remaining owner actions

Official submission: https://snh.hiringspectov.com/submission/
Format: https://snh.hiringspectov.com/submission/format/
Rules: https://snh.hiringspectov.com/rules/
AI challenge: https://snh.hiringspectov.com/tracks/ai/

Public cap: five minutes. Inspected pages contain no explicit policy on synthesized narration or edited footage, and no own-voice/face mandate was found. Do not treat silence as organizer permission. Participant should review that uncertainty and listen to the final voice before approving upload. No subjective listening review was available to the agent.

The user reports an organizer-email extension to 8 December 2026 EOD (Asia/Kolkata); the actual email was not supplied and the public timeline differed. Retain the extension email and confirm the final deadline.

1. Review the MP4, voice, registered identity and challenge selection.
2. Fill the original master deck's identity fields and re-export its PDF.
3. Upload presentation/video manually and test links signed out.
4. Submit the official form manually using actual registration details.

Nothing has been uploaded or submitted automatically.
