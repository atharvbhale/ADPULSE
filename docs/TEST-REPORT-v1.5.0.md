# ADPULSE v1.5.0 — Test and verification report

## Environment and scope

Tests were run against the unpacked source copy in the build environment. The report distinguishes backend automated tests, static syntax/compile checks, and environment-dependent checks that could not be run.

## Results

| Check | Result | Notes |
|---|---:|---|
| Backend pytest suite | **87 passed, 1 skipped** | 10.47 seconds on final recorded run |
| Python compileall | Passed | `backend/app`, `backend/tests`, `migrations` |
| TypeScript/TSX syntax transpilation | Passed | 10 `.ts`/`.tsx` source files; 0 syntax diagnostics |
| Full TypeScript project type-check | Not verified | Frontend dependencies were not fully installed in the build environment |
| Vite production build | Not verified | npm registry/network access unavailable; do not interpret syntax transpilation as a full build |
| Live Docker Compose startup | Not run here | Must be verified on the Windows target |
| PostgreSQL execution of migration 0002 | Not run here | Migration tests use the automated test database; live PostgreSQL migration must be tested on a restored scratch DB first |
| Live Gemini analysis | Not run | Requires user's provider key, quota and network |
| Browser end-to-end workflow | Not run | Frontend browser acceptance remains outstanding |

## Skipped test

One existing MP4 upload/metadata test is skipped because the source archive does not include the sample MP4 fixture. The production media volume is not bundled in this source package.

## Coverage added/extended

- Context-sensitive one-time vs subscription/trial offer terms.
- Ad-copy, model transcript and model OCR evidence matching statuses.
- Invalid, negative, reversed and out-of-range evidence timestamps.
- Dense opening-hook frame candidate sampling within a fixed cap.
- Alembic current-head readiness comparison.
- Demo entry does not invalidate a real user's session.
- Stable CSRF token behaviour across tabs.
- Login attempt throttling and legacy PBKDF2 upgrade on successful login.
- Token usage accumulation across provider attempts when usage metadata exists.
- Historical media references and cross-tenant media denial.
- Same public Meta ad reference can be saved in separate organisations.
- Product fact brand separation.
- Persisted evidence review → opportunity → experiment → variant → result → learning path.
- CSV result import validation and no partial writes on malformed input.

## Important limits

`87 passed, 1 skipped` is the backend test result; it does not certify a hosted deployment or production readiness. The PostgreSQL migration, target Compose health checks, frontend build, live AI provider, backup restoration after migration and browser interaction still need target-environment acceptance testing.
