# ADPULSE 1.1.1 — Source audit and UI reliability patch

Date: 2026-12-10 (Asia/Kolkata)
Basis: `ADPULSE-CURRENT-AUDIT-20261210-2145.zip` and the submitted ADPULSE 2.0 requirements.

## What was present in the submitted source

The repository already contains a FastAPI backend, a React/Vite frontend, a PostgreSQL Docker Compose setup, Alembic migrations, a persisted analysis-job queue, Gemini-based creative analysis, video metadata probing, model-generated timeline/transcript fields, source-linked evidence records, Creative Genome, White-Space Radar, Experiment Forge and Creative Challenge.

The sign-in screen already had a “Skip sign in · Explore demo” button. It was only visible when there was no active session, which explains why it was not visible while an existing browser session was active. The demo path created one sample ad record but did not contain a precomputed analysis or demo media.

## Confirmed source-level issues

1. The account identity block did not constrain long email/organisation text at all widths. That allowed flex content to exceed the sidebar's intended column.
2. The top bar displayed `SYSTEM READY` even though the API health state below it began as `NOT CHECKED`.
3. The page shell rendered a page heading and the module component rendered a second title for the same page, creating duplicated headings including Creative Challenge.
4. The evidence list used a green check icon for every evidence item, including model observations, advertiser claims and hypotheses. This risked making unverified material look verified.
5. The analysis screen polled queued/running jobs indefinitely. A missing worker or a job that never changed state could leave the progress display running without a clear recovery path.
6. The video timeline rendered timestamps and descriptions but did not let a user jump the video player to the relevant timestamp.
7. The page header described an unanalysed record as `GEMINI API`, implying a provider status that had not actually been checked.
8. The frontend and backend version labels were inconsistent.\n9. During a re-analysis, the previously saved diagnosis remained on screen while the progress header described the new run. Without a clear label, the old score could be mistaken for a result from the run still in progress.

## Implemented in 1.1.1

- Constrained sidebar and workspace identity text, added min-width safeguards and prevented horizontal flex overflow.
- Hid the redundant mobile-menu control that was wired to the account menu rather than a real sidebar-collapse action.
- Made the top-bar API status truthful: `API NOT CHECKED`, `API REACHABLE` or `API OFFLINE` (the `/health` endpoint is an API liveness check, not a full worker/database readiness check).
- Made demo health state explicit and removed the inaccurate default `GEMINI API` label before an analysis exists.
- Removed the duplicate module-level page title; the main page heading remains the single page title.
- Replaced universal green verification icons with separate visual treatments for model observations, hypotheses, advertiser claims and other sourced findings.
- Clearly labelled the previous saved report while a new analysis is running, so an old score is not mistaken for the new run's result.\n- Added a `Creative DNA` profile card using existing model-returned fields. Audience and emotional fields are explicitly labelled as hypotheses/inferences; no new scores are invented.
- Added timestamp actions to the video timeline. Selecting `Jump to scene` seeks the attached video to the event's source timestamp and attempts playback.
- Added a 30-second timeout to individual frontend API requests so stalled network calls fail visibly.
- Bounded a single status-polling session to five minutes. The job remains persisted and can be resumed with `Check status`; resuming reuses the existing queued/running job rather than creating a duplicate.
- Added an `Explore demo workspace` action to the signed-in account menu. The app remounts with demo state isolated from real workspace state.
- Hid or disabled import, edit, upload, analysis and workspace-management actions in read-only demo mode.
- Corrected version labels to 1.1.1.

## AI analysis assessment

The submitted backend is not merely displaying a hardcoded static report for normal signed-in analysis. `GeminiCreativeAnalyzer` constructs a Google GenAI client and calls `models.generate_content`; for video, it uploads the media to the provider, waits for processing and asks for structured scene/timestamp/transcript fields. The production analysis path also normalizes the response, validates it with Pydantic, checks copy quotations against captured copy and persists model/provenance metadata.

That confirms a real Gemini integration path exists in source. It does **not** establish that the current model/account call succeeds or that the conclusions are accurate. The submitted test report says no live Gemini request or human-labelled evaluation was run. Visual observations and audio transcripts are model-generated, not independently verified. The score is a weighted subjective creative rubric, not a measured predictor of ad results.

## Important findings that remain open

- `video.py` currently probes media metadata with FFprobe. The Gemini analysis path can return timestamped scene descriptions, but there is no local frame extraction, saved scene-thumbnail pipeline or annotated-frame artifact. Therefore this patch adds timestamp seeking, not a full frame-thumbnail storyboard.
- There is one X-Ray analysis workflow, not separately implemented Quick Scan and Deep X-Ray pipelines.
- Creative Genome aggregates saved creative patterns; it is not yet a complete multi-creative side-by-side comparison engine.
- White-Space Radar is a wording-overlap tool against user-entered product facts, not a market-wide competitor intelligence system.
- Experiment Forge generates evidence-linked test briefs; it does not yet persist experiment variants, outcomes or a performance feedback loop.
- There is no validated model for predicting CTR, ROAS or conversion lift.
- Live Gemini calls, Docker/PostgreSQL restart recovery and production browser behavior were not available for verification in this source-only environment.

## Verification performed for this patch

- `PYTHONPATH=backend python -m pytest -q`: **63 passed, 1 skipped**.
- `python -m compileall -q backend/app backend/tests`: passed.
- TypeScript/TSX syntax transpilation with the globally installed TypeScript compiler: **9 source files, 0 syntax diagnostics**.
- `npm ci --offline`: blocked because the npm cache did not contain a required package (`yallist`); a normal `npm ci` attempt timed out. A full `npm run build` / type-check therefore remains unverified.
- Docker Compose build/start and live Gemini analysis were not run in this environment.

## Data and packaging

This source ZIP intentionally excludes `.env` files, database files, SQLite `-wal`/`-shm` files, local media, dependency directories, build outputs, caches and bytecode.

The submitted audit ZIP contained `data/adpulse.db-wal` and `data/adpulse.db-shm`. These were not needed for a source-code audit and have been excluded from this release package. Treat those files as private application data; do not include them in future source archives.

This is a reliability and UI patch, not a claim that the entire ADPULSE 2.0 roadmap or production readiness is complete.
