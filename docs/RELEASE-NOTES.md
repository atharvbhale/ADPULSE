## 1.2.0 — Frame-level visual intelligence

- Backend FFmpeg sampling creates a bounded set of timestamped representative frames, with adjacent near-duplicate suppression.
- Gemini receives the original video and labelled sampled frames to produce structured frame-level observations.
- Saved analysis JSON includes frame observations and trusted extraction metadata; no database migration is required.
- Storyboard previews align to the sampled timestamps and expose a selected-frame observation inspector.
- Visual evidence may reference a validated frame ID and jump to its source timestamp.
- The Creative X-Ray score gauge has a fixed square footprint and a top-origin circular progress arc.
- Roadmap retained: v1.3 Multimodal AI and evidence engine; v1.4 Creative comparison and DNA; v2.0 Integrated Creative Intelligence Lab.

Verification: see `RELEASE-NOTES-v1.2.0.md` and `TEST-REPORT-v1.2.0.md`.

---

# Release notes — 1.1.0 (link import and report clarity)

## Added

- Optional official Meta Graph API lookup for a pasted Ad Library ID, when a server-side access token is configured.
- Explicit import states: metadata imported, API unavailable, or API not configured; a saved link remains usable in every case.
- Import support for Ad Library URLs and archived-ad render URLs, with strict host/path/ID validation and canonical URLs.
- Provenance observations for official API enrichment; metadata lookups are additive and never overwrite manually captured/reviewed copy.
- Credential stripping from API-supplied snapshot URLs before persistence.
- A plain-language “Quick Read” on the X-Ray report showing the standout finding, first thing to check, evidence count and confidence caveat.
- A stricter X-Ray prompt for complete extraction of material numeric/offer claims across scenes, plus a conservative audit that flags numeric/offer claims present in timeline or transcript but missing from linked evidence quotes. The audit flags gaps; it does not invent evidence.
- Meta importer setup, coverage and compliance documentation.

## Security and data handling

- The optional API token stays server-side and is sent in an Authorization header to the fixed Graph API host.
- Public Meta pages are not scraped; the importer does not follow redirects or fetch arbitrary URLs.
- `.env.example` now contains placeholders only; the previously populated Gemini key-like value was replaced with a blank/configuration placeholder.
- The source archive's local SQLite database and WAL files are excluded from the release package.

## Verification

- Backend: 63 passed, 1 skipped in the local test environment.
- Live Meta API lookup: not verified without a user-authorized Meta Ad Library API token. Commercial ads in India may not be available through the official API.
- Frontend production build and Docker rebuild: pending verification. `npm ci` timed out while attempting to reach the npm registry in this environment.
- Live Gemini analysis: not run as part of this source-only update.

---

# Release notes — 1.0.0-alpha.1 (Stage 1 foundations)

## Added

- Registration, login, logout, server-side session revocation and CSRF protection.
- Organisation and membership models, role checks and organisation-scoped workspace/ad/media/analysis/job APIs.
- Alembic initial adoption migration and legacy SQLite upgrade test.
- Production setting validation for secure session cookies and explicit origins.
- AI provenance columns for prompt/model version, provider token counts, retry/fallback, and processing duration.
- Readiness endpoint checking database connectivity and migration revision.
- Partial unique index for one active analysis job per ad.
- Durable database-backed analysis queue with persisted request payload, separate worker process, claim leases, heartbeat, crash recovery and bounded attempts.
- Unique analysis-to-job linkage to safely finish a job after a worker crash between result persistence and job completion.
- Updated engineering docs, migration guide, security/privacy notes and five-minute interview demo guide.

## Fixed

- Removed the MySivi-specific hardcoded evidence synthesis path.
- Removed unused legacy analyzer/verification backup modules after confirming no live imports.
- Replaced import-time `create_all`/hand-written startup DDL with Alembic-managed schema evolution.
- Closed the active-job read/insert race at the database constraint layer.
- Removed API-process `BackgroundTasks` from analysis jobs; API restart no longer discards the persisted queue. Legacy in-process jobs without their original payload are explicitly failed during migration and must be resubmitted.
- Prevented cross-organisation object access through ad/workspace/media/analysis/job endpoints covered by regression tests.
- Fixed default model identifier from the previously ambiguous `gemini-2.5-flash` fallback to `gemini-3.8-flash` for the configured default as of 2026-12-10.

## Preserved

- Existing ADPULSE UI/product concepts, ad ingestion, manual copy capture, media upload, Gemini analysis service, evidence verification, workspace experience and analysis history.
- Meta URL parsing remains validation/registration only; no unofficial scraping was introduced.

## Verification

- Backend: 53 passed, 1 skipped.
- Fresh and representative legacy SQLite migration: passed.
- Frontend TS/TSX syntax transpilation: 9 files, 0 syntax errors.
- Full frontend type-check/build, Docker, live Gemini, hosted PostgreSQL, ten-ad evaluation and public deployment: not verified.

## Not included in this alpha

Object storage/signed URLs, rate limiting, password reset/email verification, membership administration, complete AI cost metering, human-labelled evaluation, responsive X-Ray redesign, fully interactive evidence charts, demo workspace, experiment outcome loop, CI/CD, monitoring and public hosting.


## 1.1.2 — Analysis visibility and frame storyboard

- Restores the most recent persisted analysis job when a creative is selected or the browser is refreshed.
- Distinguishes queued, running, failed and saved-analysis states in the page header.
- Adds separate API liveness and API/database readiness checks. The UI does not claim that the worker is healthy based on these checks.
- Separates captured source fields (primary text, headline, description and CTA metadata) from model-extracted on-screen text and spoken transcript.
- Generates up to eight representative video frame thumbnails locally in the browser from actual timeline timestamps, with buttons that seek the original player. If browser capture is unavailable, timestamp navigation remains available.
- Labels Creative Genome score as a workspace mean across unique creative versions, distinct from the selected creative's individual X-Ray score.
- Expands a single Experiment Forge brief to use the available content width.

No database migration or destructive data operation is required.
