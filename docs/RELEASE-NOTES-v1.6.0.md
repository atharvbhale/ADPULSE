# ADPULSE v1.6.0 — Submission release candidate

## Purpose

v1.6.0 consolidates the supplied v1.5.0 source tree for a technical submission. It focuses on clearer source-data visualisation, safer interpretation language, and a more reliable competitor-research automation workflow. It does **not** claim certification as a production deployment.

## Product changes

- Overview now separates saved collection metadata from analysis history.
- Added workspace views for source mix, creative-format metadata, captured CTA labels, advertiser counts, and records saved by database capture date.
- Added interpretation notes stating that workspace counts are not market share, spend, impressions, reach, engagement, or campaign performance.
- Clarified the limits of model-generated hooks, audience/emotion interpretations, and evidence coverage.
- Existing evidence review, source-aware quote status, video timeline, storyboard, creative comparison and experiment-learning modules are retained.

## n8n workflow changes

`n8n/workflows/adpulse-apify-gemini-report.json` is rebuilt specifically for `laptime/facebook-ad-library-scraper`:

1. Validate incoming request and clamp requested records to 1–100.
2. Start an Apify Actor run asynchronously with a bounded wait.
3. Retrieve the run status with a second bounded wait.
4. Poll actor status with a bounded loop (up to five status checks, each waiting at most 60 seconds), then retrieve dataset items separately with `Accept-Encoding: identity`.
5. Normalize the documented Laptime field names and deduplicate by `adArchiveId`.
6. Use Gemini structured synthesis when it succeeds.
7. On actor failure, return a report explicitly stating that no live source records were collected; no fake or cached records are substituted.
8. On Gemini failure or invalid JSON, create a deterministic summary from the returned source records and label the mode as deterministic fallback. Model record IDs are checked against collected IDs; unknown IDs are removed, and excerpts are labelled as exact-copy matches or unverified.
9. Render source counts, format/CTA distributions, record-level evidence links, limitations and recommendations into a PDF through Gotenberg.

The n8n workflow remains a separate orchestration/report path. It does not persist its output into the ADPULSE PostgreSQL workflow tables.

## Security and local deployment changes

- Host ports for the API, frontend and n8n editor are bound to `127.0.0.1` by default.
- Apify and Gemini API keys are not passed into the n8n container through Compose environment variables. Configure them as n8n Header Auth credentials after importing the workflow.
- Gotenberg remains internal to the Compose network.

## Data and migration

- No new database migration is introduced in v1.6.0.
- Existing Alembic revisions are unchanged.
- Existing PostgreSQL, media and n8n named volumes must be preserved.
- No database reset or Docker volume removal is required.

## Verification

- Backend regression suite: **87 passed, 1 skipped**.
- The skipped test requires an MP4 fixture that is intentionally not included in the source archive.
- Workflow JSON parses: 22 nodes and 21 connection groups; all node references resolve.
- All 10 n8n Code nodes pass JavaScript syntax validation; the mapping, duplicate grouping, evidence validation, fallback and HTML report paths pass an in-memory smoke harness.
- Python compile checks and Docker Compose YAML parsing passed. Ten frontend TypeScript/TSX files pass syntax transpilation; full type-check/build remains unverified.
- Full frontend type-check/build could not be completed because package dependencies could not be installed in the build environment.
- Live Apify, live Gemini, n8n runtime, Gotenberg conversion, target Windows Docker Compose and browser acceptance were not executed here.

See `docs/TEST-REPORT-v1.6.0.md` for verification details and limits. Do not call this a production-certified release until target-environment acceptance is complete.
