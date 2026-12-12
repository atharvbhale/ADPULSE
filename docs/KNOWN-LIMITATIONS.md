# Known limitations — Stage 1

## Architecture and operations

- Analysis requests are persisted and run by a separate DB-polling worker with expiring leases/heartbeat and bounded recovery after process death. The real Postgres/Docker multi-worker path has not yet been run in this environment. Cancellation and a separate dead-letter queue/UI are not implemented.
- Media bytes use local disk. No S3/R2 adapter, signed URLs or object lifecycle exists.
- No rate limiting for registration/login/upload/analysis and no distributed abuse control.
- No CI/CD, production monitoring, error reporting, alerting, automated backups or restore drill.
- Docker and PostgreSQL operations were not run in this execution environment; SQLite tests exercise the queue state/lease recovery logic, not PostgreSQL `SKIP LOCKED` concurrency.

## Identity and organisation

- No password-reset or email-verification workflow.
- No self-service invitations, membership administration or role changes. The model supports role values but the UI/API for managing members is not present.
- Login selects the first membership; a user-facing organisation switcher for multi-organisation users is not implemented.
- Legacy database rows migrate into an unclaimed legacy organisation; automated ownership-claim flow is absent.
- No account/organisation deletion, retention scheduler or complete privacy-request workflow.

## AI and evidence

- Live Gemini model path untested without a key.
- Model fallback candidates have not been integration-tested against this project/API account.
- Token usage is saved only when returned. Estimated cost remains null; no dated pricing calculator or usage ledger.
- No measured ten-ad human evaluation; no WER/CER/timestamp/evidence metrics are claimed.
- Prompt-injection resistance has not been adversarially evaluated.
- Model-generated OCR/transcription and strategic hypotheses remain unverified unless a reviewer checks the original.

## Product and UI

- The existing intelligence modules are retained but not all are proven as fully database-backed, production workflows.
- X-Ray panel collapse/expand, timestamp seek, source navigation and small-screen behavior are not comprehensively tested.
- Current chart summaries are descriptive. Click-to-filter/click-to-evidence chart interactions are not complete or verified.
- Demo workspace with precomputed keyless analyses is not implemented.
- Experiment-outcome import/feedback loop and actual performance integration are not implemented.
- Meta URL import validates/registers a reference only; it does not scrape Meta or fetch ad media.

## Build and release verification

- Full TypeScript type-check and Vite production build were blocked in this environment because npm dependency installation could not complete; only syntax transpilation was executed.
- `npm audit` was not repeated after code changes. The submitted v0.8 audit recorded zero production frontend vulnerabilities at baseline, but that is not a current audit.
- `pip-audit` and Ruff were unavailable for a fresh run in this environment.
- No public deployment was performed.
