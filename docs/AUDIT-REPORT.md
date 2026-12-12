# ADPULSE audit report — Stage 1 delta from v0.8.0

## Baseline from submitted audit

The supplied `AUDIT-REPORT.md` recorded: 47 backend tests passed and 1 skipped; Ruff 84 findings (50 auto-fixable); TypeScript compile clean; frontend build successful; production npm audit 0 vulnerabilities. It did not run pip-audit, Docker/PostgreSQL or live Gemini. Approximate repo size: 7.2k lines / 82 files.

## Re-audit / implementation changes

| Audit area | Stage 1 result |
|---|---|
| Anonymous access to ads/workspaces/media/analysis/job routes | Fixed for covered routes; all require session context. |
| Workspace as an ineffective tenant boundary | Fixed for covered routes; organisation derived from membership and workspace ownership joined server-side. |
| Synthetic MySivi-specific evidence | Removed from the production analysis path; regression tests added. |
| Non-durable background jobs | Implemented as a persisted DB queue plus separate worker, claim lease/heartbeat, crash recovery and bounded attempts. SQLite recovery tests pass; Docker/Postgres runtime recovery remains unverified. |
| Startup `create_all` and raw `ALTER TABLE` | Removed from main application import/start path; moved to Alembic baseline migration. |
| Schema adoption | Initial Alembic baseline and representative legacy SQLite preservation test added. PostgreSQL customer-data migration not run. |
| Duplicate active job race | Database partial unique index added and tested for SQLite; PostgreSQL-specific index path is declared but not integration-tested. |
| AI provenance | Prompt/model/token/retry/fallback/processing columns added. Cost stays null. Live provider metadata unverified. |
| Rate limiting | Still missing. |
| Media storage | Still local disk; no private object storage/signed URLs. |
| Password reset/email verification/invitations | Still missing. |
| UI charts/layout/demo/experiment outcome loop | Not completed in Stage 1. |
| CI/CD/monitoring/backup/restore/public deployment | Not completed. |

## Current tests

`python -m pytest -q`: 53 passed, 1 skipped. Current detailed command results are in `TEST-REPORT.md`.

## Priority judgement

- P0 resolved: unauthenticated API exposure for tested routes; organisation isolation in covered API operations; brand-specific synthetic evidence; import-time schema mutation.
- Job durability is implemented in the code path and covered by queue-persistence, lease-reclaim and result-commit recovery tests; production Postgres/Docker process-restart evidence is still outstanding, so v1.0 acceptance remains open.
- P1 partly improved: Alembic, unique active-job index and AI provenance; rate limiting, object storage and usage/cost accounting remain open.
- P2/P3 mostly deferred: UI polish, automated frontend tests, demo mode, product loop and operations tooling.

This audit does not declare the product production-ready or commercially validated.
