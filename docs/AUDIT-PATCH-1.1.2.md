# ADPULSE 1.1.2 — Follow-up audit and implementation notes

Date: 2026-12-10

## Scope

This patch addresses the remaining issues observed in the follow-up recording: job state was not restored after refresh, analysis status could remain ambiguous, platform-supplied copy fields were conflated with extracted creative content, score labels did not explain their aggregation scope, Experiment Forge left unused space for a single brief, and the API badge did not distinguish liveness from database readiness. It also adds a browser-generated frame storyboard from the existing timeline.

## Changes made

1. **Persisted job restoration:** added `GET /api/v1/ads/{ad_id}/analysis-jobs/latest`. The route calls the existing tenant-scoped ad access check and returns the latest job or `null`. The frontend loads it alongside saved analyses when an ad is selected. Queued/running and failed jobs remain visible after refresh, and the previous saved analysis is explicitly labelled when it is not the result of the latest job.
2. **Analysis status clarity:** page status now distinguishes queued, running, complete, failed and saved-result states. A job that remains active after the local five-minute polling window can be resumed using the existing Check status action without creating a duplicate job.
3. **Source provenance clarity:** source-record primary text, headline, description and CTA metadata are displayed as separate fields. On-screen text and speech are explicitly labelled as model-extracted, while the transcript remains marked unverified.
4. **Score scope clarity:** Creative X-Ray is labelled as the selected analysis score. Creative Genome explains that its mean is calculated from the latest saved score for each unique creative version for the selected advertiser. The metrics are not treated as interchangeable.
5. **Experiment Forge layout:** a single generated brief spans the available content width rather than occupying half of a two-column grid.
6. **API/readiness status:** the frontend checks `/health` and `/ready` separately. `API + DB READY` means API liveness and database/migration readiness passed; it does not claim that the background worker is healthy. A database readiness failure is distinguished from an unreachable API.
7. **Video frame storyboard:** the browser loads the original video through the existing authenticated media endpoint, seeks to up to eight model-returned scene timestamps, and captures thumbnail data locally in a canvas. Selecting a card seeks the visible video player. If cross-origin/media policy or browser decoding prevents capture, the timestamped scene list remains available.
8. **Version labels:** frontend and backend version identifiers are updated to 1.1.2.

## Data and security

- No database migration was added.
- The new job endpoint is read-only and uses the existing tenant access check.
- No database, analysis, ad, workspace or uploaded media rows are modified by job restoration or storyboard capture.
- Storyboard images are generated in browser memory and are not uploaded to the API.
- No secrets or live environment files are included in the release archives.

## Verification

- Backend regression tests: **64 passed, 1 skipped**.
- Python bytecode compilation: passed.
- TypeScript/TSX syntax transpilation: **10 source files, 0 syntax diagnostics**.
- Full TypeScript project type-check and Vite production build: **not verified**. `npm ci` timed out before installing the complete dependency tree; `tsc -b` consequently could not resolve React and several type packages.
- Live API/browser media CORS, storyboard frame capture, Docker rebuild/restart and Gemini provider execution: not exercised here and must be verified on the user's machine.

## Known limitations

- Frame thumbnails are generated client-side on demand, up to eight per current analysis. They are not persisted, annotated with object-detection boxes, or served as reusable backend artifacts.
- The job header shows the persisted job state. Worker health is not independently probed; a queued job can still require worker log inspection.
- The analysis score remains a qualitative creative rubric, not a validated predictor of CTR, ROAS or conversions.
