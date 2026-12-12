# ADPULSE v1.6.0 — Final integration validation

Validation date: 2026-12-12

## Source reconstruction

The latest `ADPULSE-v1.5.0-N8N-SUBMISSION` upload was flattened at the ZIP root. That layout can overwrite files that share the same basename (for example, `main.py`, `workflow.py`, and `__init__.py`) and is not a safe source tree for a release build.

The integrated release was therefore reconstructed from the earlier intact `ADPULSE-v1.5.0-SOURCE-FOR-REVIEW` archive in this conversation. Its Windows-style ZIP path separators were normalized to ordinary directory separators. The 20-file v1.6.0 overlay was then applied according to its manifest. No database migration was added.

## Checks completed in the build environment

| Check | Result | Notes |
|---|---|---|
| Backend pytest suite | **87 passed, 1 skipped** | The skipped test requires an MP4 fixture not included in the source package. |
| Python compile checks | **Passed** | `backend/app`, `backend/tests`, and `migrations`. |
| Docker Compose YAML parse | **Passed** | Six services parsed: `db`, `api`, `worker`, `frontend`, `n8n`, `gotenberg`. Docker daemon startup was not available here. |
| n8n workflow JSON and graph | **Passed** | 22 nodes; all referenced source and destination nodes resolve. |
| n8n Code node JavaScript syntax | **Passed** | All 10 Code nodes passed Node.js syntax checking. This is not a live n8n execution. |
| Frontend TypeScript/TSX syntax | **Passed** | 10 source files transpiled with zero syntax diagnostics. This is syntax-only. |
| Full frontend type-check and Vite build | **Not verified** | `npm ci` timed out in this environment. The subsequent build stopped on missing type packages in the incomplete dependency installation. This does not establish a source-code type error or a successful build. |

## Checks still required on the target Windows machine

1. Run `npm ci` and `npm run build` in `frontend/` with a complete dependency install.
2. Run `docker compose config` and start the stack using the existing `.env` and named volumes.
3. Confirm API readiness at `http://localhost:8000/ready` and frontend access at `http://localhost:3000`.
4. Back up PostgreSQL and media data before any valued installation upgrade.
5. Import the n8n workflow, assign Apify and Gemini Header Auth credentials, execute a small test, and inspect the PDF output.
6. Verify upload, analysis, evidence review, creative comparison, experiments, CSV import, responsive layout, and persisted state in the browser.

## Release qualification

This archive is an integrated **submission release candidate**, not a production certification. Backend regression tests and the listed static/workflow checks passed. Full frontend build, Docker startup on Windows, live Apify/Gemini execution, Gotenberg PDF conversion, database backup/restore acceptance, and browser end-to-end acceptance remain outstanding.

Preserve your existing `.env`, PostgreSQL volume, media volume, and n8n volume. Never run `docker compose down -v` as an upgrade step.
