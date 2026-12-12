# ADPULSE 1.1.2 — Analysis visibility and video storyboard

This release builds on the 1.1.1 UI reliability patch.

## Included changes

- Restores the latest persisted analysis job for the selected ad after navigation or a browser refresh.
- Shows `QUEUED`, `RUNNING`, `COMPLETE`, `LAST ATTEMPT FAILED`, or `SAVED RESULT` in the analysis status area. A prior saved report is explicitly labelled when a newer job is active or failed.
- Adds `GET /api/v1/ads/{ad_id}/analysis-jobs/latest`, scoped through the authenticated user's organization and existing ad-access check.
- Checks API liveness and database readiness separately. The interface does not claim the worker is healthy from these two checks; worker health still needs log or job-state verification.
- Separates source-record fields (primary text, headline, description and CTA metadata) from model-extracted on-screen text and spoken transcript.
- Adds a browser-side storyboard that captures up to eight representative frames from the actual video at the model-returned scene timestamps. Thumbnails are generated locally in the browser and are not uploaded again. If browser capture fails, the timestamped scene list remains available.
- Clarifies that Creative X-Ray displays the selected creative's score while Creative Genome displays a mean across unique creative versions for the selected advertiser.
- Uses the full available width for a single Experiment Forge brief.
- Updates frontend and backend version identifiers to 1.1.2.

## Data safety

No database migration is included. The new analysis-job route is read-only. No existing analysis, ad, media or workspace rows are changed by loading the latest job. The browser-side storyboard only reads the existing media endpoint. Existing Docker volumes should be preserved.

## Windows PowerShell deployment

Run these commands from the existing project directory after overlaying the patch files:

```powershell
cd "C:\Users\athar\projects\ADPULSE-v1.0.0-alpha.1-stage1"
docker compose build api worker frontend
docker compose up -d --no-deps api frontend
docker compose up -d --no-deps worker
docker compose ps
```

Do not use `docker compose down -v` or remove named volumes.

## Verification performed in the source workspace

- Backend tests: 64 passed, 1 skipped.
- Python compilation: passed.
- TypeScript/TSX syntax transpilation: passed for the application source files.
- Full TypeScript project build and Vite production build: not verified. `npm ci` timed out in this environment before dependencies were fully installed.
- Browser frame extraction, media CORS behavior, live Gemini analysis and Docker runtime: require verification in the user's running environment.
