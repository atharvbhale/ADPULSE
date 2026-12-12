# ADPULSE assessment implementation and verification status

## Added in this handoff

- Applied the supplied cumulative v1.5.0 patch to the supplied current source tree.
- Added `n8n/workflows/adpulse-apify-gemini-report.json`, an importable 11-node workflow: webhook intake, input validation, Apify Actor run, record normalization, Gemini structured synthesis, deterministic metadata-completeness scoring, HTML report generation, HTML-to-file conversion, Gotenberg PDF conversion, and PDF webhook response.
- Added `n8n` and `gotenberg` Compose services and an isolated `adpulse_n8n` named volume. Existing `adpulse_postgres` and `adpulse_media` volume declarations are retained.
- Added n8n setup and request instructions in `n8n/README.md`.

## Verification performed in the build environment

| Check | Result |
|---|---|
| Backend pytest suite | 87 passed, 1 skipped |
| Python compileall (`backend/app`, `backend/tests`, `migrations`) | Passed |
| n8n workflow JSON parse | Passed; 11 nodes, 10 connections |
| Docker Compose YAML parse | Passed; services: db, api, worker, frontend, n8n, gotenberg |
| Frontend production build | Not completed: frontend npm dependencies are not installed in this environment (`react` and `lucide-react` missing) |
| Live Docker startup / n8n execution / Apify / Gemini / Gotenberg | Not run |
| PostgreSQL migration 0002 against restored scratch DB | Not run as part of this handoff |

## Important functional boundaries

- The deterministic score is metadata completeness only, not a performance, persuasion, CTR, ROAS, conversion, revenue, or lift prediction.
- Gemini synthesis is based on the supplied Apify records and is not independent verification.
- Apify Actor input schemas differ. The workflow accepts `actorInput` and passes it to the configured Actor; adapt the JSON to that Actor's documented schema.
- This n8n workflow returns a PDF and does not currently persist its result into ADPULSE PostgreSQL workflow tables.
- The workflow requires private `.env` values and a manual import/activation in n8n. No provider credentials are bundled.
- The v1.5.0 database migration must still be tested against the separately restored scratch database before any live upgrade. Do not use destructive Docker volume or database reset commands.
