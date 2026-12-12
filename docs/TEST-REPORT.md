# Test report — ADPULSE 1.1.0

Run date: 2026-12-10 (Asia/Kolkata). Source: v1.1.0 working tree prepared from the uploaded ADPULSE source archive.

## Executed checks

| Command/check | Result | Notes |
|---|---|---|
| `PYTHONPATH=backend python -m pytest -q` | **63 passed, 1 skipped** | Includes the Meta importer/parser/API-mocked tests and numeric-claim evidence coverage tests. |
| `python -m compileall -q backend/app backend/tests` | Passed | No Python syntax/bytecode compilation errors. |
| TypeScript/TSX `transpileModule` syntax check | Passed | 9 source files, 0 syntax diagnostics; this is not a full type-check. |

## Added v1.1 coverage

- Meta Ad Library URL validation, canonicalization and duplicate-ID rejection.
- Import fallback when no Meta token is configured; no external request is made in that case.
- Mocked Meta Graph API response normalization, matching-ID validation and snapshot-URL credential stripping.
- API failure/permission fallback that preserves the saved source reference.
- Route enrichment that fills missing fields without overwriting manually captured copy.
- Detection of material numeric/offer claims in source timeline/transcript that lack corresponding source-linked evidence quotes.

## Blocked or not run

| Check | Status | Reason |
|---|---|---|
| `npm ci` | Blocked | Attempt timed out while trying to reach the npm registry in this execution environment. The partial `node_modules` directory was removed from the release package. |
| `npm run build` | Not verified | Dependencies could not be installed, so the production TypeScript/Vite build was not completed. |
| Docker Compose build/start | Not run | Docker daemon was not available for this source-only execution. |
| Live Meta API lookup | Not verified | No user-authorized Meta Ad Library API token was supplied. Mocked responses only were tested. |
| Live Gemini analysis | Not run | No live provider request was made. |
| Hosted PostgreSQL migration and restart/concurrency test | Not run | No external PostgreSQL/Docker environment was available. |
| Ruff/static lint | Not run | Ruff is not installed in this environment. |

## Interpretation

The backend regression suite and Python compilation pass. They establish the behavior covered by unit/API tests, not live Meta API availability, full frontend correctness, Docker deployment, model accuracy or production readiness. Meta's Ad Library API has region/ad-category coverage restrictions; a successful link parse does not imply that Meta will provide the metadata or media for that ad. See [Meta import](META-IMPORT.md) and [Production readiness](PRODUCTION-READINESS.md).
