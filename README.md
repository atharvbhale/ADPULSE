# ADPULSE v1.6.0

**Proof-first creative review and experiment-learning workspace**

ADPULSE helps a performance-marketing team inspect an advertising creative, trace observations to source material, review findings, turn accepted findings into experiments, and retain observed results and learnings. It is not an attribution platform and does not predict CTR, ROAS, revenue, conversions or campaign lift.

> **Release status:** v1.6.0 submission release candidate. Backend regression suite: **87 passed, 1 skipped**. The updated n8n workflow JSON and Code-node syntax were statically checked. Full frontend dependency installation/build, target Docker Compose, live Apify, live Gemini, Gotenberg PDF and browser end-to-end acceptance remain unverified here. Do not describe this archive as production-certified. See `docs/TEST-REPORT-v1.6.0.md` and `docs/UPGRADE-v1.6.0.md`.

## Product workflow

1. Create an organisation and workspace.
2. Add a creative through authorised copy/media capture or a Meta Ad Library reference.
3. Run Creative X-Ray with the configured Gemini API key and worker.
4. Inspect source-linked observations, quote checks, evidence limitations and timestamps.
5. Add workspace/brand-specific product facts; facts remain user-provided unless independently checked.
6. Accept, edit or reject individual findings.
7. Turn an accepted finding into an opportunity and a tracked experiment.
8. Add control/variant records, enter observed results or import a CSV, and record a learning.

## Cumulative release milestones

### v1.3.0 — Trust and reliability

- Product offer requirements are contextual: trial duration applies to trials; renewal/billing/cancellation checks apply only where recurring terms are relevant.
- Quote matching distinguishes ad copy, model transcript and model OCR. Model transcript/OCR matches are not represented as independent truth verification.
- Evidence timestamps are checked against the analysed asset duration; invalid intervals are marked and confidence is lowered.
- Video sampling gives denser attention to the opening hook and spreads remaining samples across the creative within the configured cap.
- `/ready` compares database revisions with the actual Alembic script heads.
- Demo entry no longer logs out an authenticated real user.
- Login throttling, stable per-session CSRF derivation, password-hash upgrade on successful login, organisation-scoped public-ad identity and attempt-level token accounting were added.

### v1.4.0 — Creative intelligence workspace

- Added persistent, workspace- and brand-scoped product facts.
- Added persisted human evidence review decisions: accept, edit and reject.
- Added persisted evidence-linked opportunities.
- Added asset-version-specific historical media endpoints.
- Reworked Creative Library and added a two-to-four creative comparison view.
- Replaced the quiz-style Challenge interaction with evidence review actions.
- Removed headline 0–100 persuasion/performance-style scoring from key UI surfaces in favour of source and dimension counts.

### v1.5.0 — Experiment and learning workflow

- Added experiment records, status transitions, variants, manual results and learning notes.
- Added bounded CSV result import with validation and no partial insertion on malformed input.
- Added tenant/workspace scoping across workflow resources.
- Added explicit demo-mode sample-data messaging and multi-creative fictional sample records.
- Demo edits are local to the browser and are illustrative; they do not create live Gemini analyses or real campaign metrics.

### v1.6.0 — Submission hardening and research reporting

- Added source-aware Overview visualizations for saved source mix, creative-format metadata, captured CTA labels, represented advertisers and database save-date cadence.
- Clarified that saved-record counts are not campaign delivery, market share or performance metrics.
- Rebuilt the n8n competitor-research workflow around the Laptime Facebook Ad Library Scraper: asynchronous actor start, bounded run wait, dataset retrieval and `Accept-Encoding: identity`.
- Normalized Laptime fields using `adArchiveId`, `pageName`, `title`, `body`, `ctaText`, `mediaType`, `publisherPlatforms`, `daysActive`, `thumbnailUrl`, `linkUrl` and `url`.
- Added explicit no-data collection fallback and deterministic Gemini fallback. Neither path fabricates competitor records or claims deterministic output is AI analysis.
- Improved the PDF with source counts, concept counts, source-field coverage, CTA/format distributions, evidence caveats and source links.
- Bound host API, frontend and n8n ports to loopback by default. Apify/Gemini credentials are managed as n8n Header Auth credentials, not injected into the n8n container.

These are code and workflow improvements; target-environment acceptance is still required.

These are cumulative milestones in this package, not independently certified historical build artifacts.

## What is persisted

Live-mode API resources are backed by SQLAlchemy records and the additive Alembic migration `0002_workflow_records`:

- Product facts (organisation, workspace and brand scoped)
- Evidence review decisions and snapshots
- Opportunities tied to reviewed evidence
- Experiments and their variants
- Experiment result observations
- Learning notes

The new API router is mounted at `/api/v1/workflow`. Principal endpoints:

- `GET/POST /product-facts`, `DELETE /product-facts/{id}`
- `GET/POST /reviews`
- `GET/POST /opportunities`
- `GET/POST /experiments`, `PATCH /experiments/{id}`
- `POST /experiments/{id}/variants`
- `GET/POST /experiments/{id}/results`
- `POST /experiments/{id}/results/import`
- `GET/POST /learnings`

All routes require the existing authenticated organisation context and apply workspace/tenant checks. CSV import has file-size/row bounds and validates metrics, dates, variants and finite numeric values. Imported results are observations only; no automatic winner declaration is made.

## Architecture

| Layer | Implementation |
|---|---|
| Frontend | React 19, TypeScript, Vite, Lucide and custom CSS |
| API | FastAPI, Pydantic, SQLAlchemy 2 |
| Identity | Server-side opaque sessions, CSRF protection, PBKDF2-HMAC-SHA256 |
| Database | PostgreSQL 16 in Compose; SQLite supported for local tests/development |
| Migrations | Alembic; cumulative migration `0002_workflow_records` |
| AI | Google Gemini SDK with structured response validation and provider metadata where available |
| Media | Local filesystem volume, Pillow/ffprobe/FFmpeg-assisted inspection |
| Jobs | Separate worker with persisted job records, lease/heartbeat and retry handling |
| Orchestration | Docker Compose: `db`, `api`, `worker`, `frontend` |

## Local Docker run (Windows PowerShell)

Use your existing `.env`; do not overwrite it with `.env.example`. For a fresh install only, copy `.env.example` to `.env` and set a strong `POSTGRES_PASSWORD` privately. A Gemini API key is required for live model analysis; demo exploration does not require one.

```powershell
docker compose config --services
docker compose up --build -d
docker compose ps
Invoke-RestMethod http://localhost:8000/ready
```

Open `http://localhost:3000`. Host services are bound to `127.0.0.1` by default and are not intended to be directly internet-facing. API docs are at `http://localhost:8000/docs`.

**Existing installation:** read `docs/UPGRADE-v1.6.0.md` before replacing files. This release adds no database migration. Preserve the existing Compose project name and named volumes. Never use `docker compose down -v`, `docker volume rm`, volume pruning or database reset commands.

## Local development

Requirements: Python 3.12/3.13, Node 22, FFmpeg/ffprobe for video processing.

```powershell
Copy-Item .env.example .env  # only for a genuinely fresh install
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
$env:PYTHONPATH = "backend"
python -m alembic upgrade head
python -m uvicorn app.main:app --app-dir backend --reload --host 127.0.0.1 --port 8000
```

In another terminal:

```powershell
Set-Location frontend
npm ci
npm run dev
```

Run the worker in a third terminal using the same Python environment and server configuration:

```powershell
$env:PYTHONPATH = "backend"
python -m app.worker
```

## Safety and evidence semantics

- A matching phrase in a model-generated transcript or OCR output means the phrase was found in that model-derived representation. It does not independently prove the statement is true.
- `matched_to_model_transcript_unverified` and `matched_to_model_ocr_unverified` are not external verification statuses.
- A human review decision is separate from external factual verification.
- Product facts are user-provided source material until a person attaches independent supporting evidence.
- Demo sample creatives, analyses and results are fictional/illustrative. Demo edits are stored in browser local storage, not in the live database.
- The White-Space Radar remains a keyword-overlap aid against the selected/source data, not a market-wide semantic discovery engine.
- Competitor collection must use lawful, authorised sources. The app does not scrape arbitrary competitor ad media.
- No campaign winner is determined from the AI analysis or from a single entered metric.

## Known limitations before a real customer pilot

- The supplied demo creative records are copy-only; the demo does not include licensed video/image examples or precomputed frame evidence.
- Live Gemini analysis depends on a correctly configured API key, provider quota, network and model availability. It was not live-tested for this package.
- Model transcript/OCR is not independent ground truth. Build and maintain a human-labelled evaluation set before making accuracy claims.
- Login throttling is process-local; a horizontally scaled deployment needs a shared rate-limit store or gateway policy.
- There is no full password-reset/email-verification/invitation workflow, comprehensive audit log, configurable retention/deletion policy or hosted tenant administration suite.
- The CSV import records user-supplied measurements; metric definitions, attribution windows, sample size and confounders still require human review.
- Client-facing share links/PDF reporting and campaign-platform integrations are not included as certified capabilities.
- The complete frontend build, Docker deployment and live PostgreSQL migration must be verified in the target environment before submission to a real client.

## Documentation

- `docs/RELEASE-NOTES-v1.3.0.md`
- `docs/RELEASE-NOTES-v1.4.0.md`
- `docs/RELEASE-NOTES-v1.5.0.md`
- `docs/RELEASE-NOTES-v1.6.0.md`
- `docs/FEATURE-MATRIX-v1.6.0.md`
- `docs/LOOM-SCRIPT-v1.6.0.md`
- `docs/TEST-REPORT-v1.6.0.md`
- `docs/UPGRADE-v1.6.0.md`
- Existing architecture, security, privacy, AI pipeline, operations and history documents remain under `docs/`.


## n8n automation (assessment integration)

The repository includes an importable n8n workflow under `n8n/workflows/`. It starts the Laptime Apify Actor, waits for its run status, retrieves dataset items separately, normalizes records, requests Gemini synthesis, falls back deterministically when providers fail, and generates a PDF through Gotenberg. See `n8n/README.md` and `docs/UPGRADE-v1.6.0.md` for credential setup and the webhook contract. This workflow is separate from the core authenticated application API and does not write its output to PostgreSQL. The score is not a campaign-performance prediction.
