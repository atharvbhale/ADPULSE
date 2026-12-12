# v1.0 implementation plan — staged delivery

## Stage 1 — Integrity and SaaS foundation (this release)

- [x] Remove brand-specific evidence synthesis and add regression coverage.
- [x] Add registration/login/logout, session expiry/revocation and CSRF.
- [x] Add organisations/memberships and organisation-scoped API access.
- [x] Add Alembic adoption baseline and test SQLite legacy data preservation.
- [x] Enforce one active job per ad with partial unique index.
- [x] Persist available AI prompt/model/token/retry/fallback/processing metadata.
- [x] Add readiness and production configuration checks.

## Stage 2 — Reliability/security (required before public users)

- [x] Persistent DB-backed queue + isolated worker; persisted payload, lease/heartbeat and bounded crash recovery.
- [ ] Verify worker restart and multi-worker concurrency on PostgreSQL/Docker; add explicit cancellation and dead-letter inspection.
- [ ] Private S3-compatible media store, signed URLs and object lifecycle.
- [ ] Rate limits, registration/analysis abuse limits and audit log.
- [ ] Password reset, verified email, invitations and membership administration.
- [ ] Upload malware scan, EXIF policy and safe media-probe resource limits.
- [ ] PostgreSQL integration tests and restore drill.

## Stage 3 — AI evaluation

- [ ] Ten authorised diverse ads and independent human references.
- [ ] Actual model calls and per-ad provenance.
- [ ] WER/CER/timestamp/evidence/classification/dimension/latency/failure/cost report.
- [ ] Versioned model pricing/usage budget; no unknown-cost unlimited analysis.

## Stage 4 — Product completeness

- [ ] Adaptive X-Ray with collapsible source/preview, seek-to-evidence and responsive behavior.
- [ ] Interactive evidence charts based on persisted database data.
- [ ] Confirm the data lineage of each intelligence module.
- [ ] Brand facts and source-backed knowledge management.
- [ ] Experiment brief, launch/outcome CSV import and learning loop.
- [ ] Clearly labelled no-key demo workspace with precomputed sample data.

## Stage 5 — Operations and commercial validation

- [ ] CI/CD, monitoring, error reporting, backups, restore and rollback.
- [ ] Full Docker startup, frontend production build and hosted PostgreSQL test.
- [ ] Public deployment with verified URL and uptime monitoring.
- [ ] User research and paid pilot before commercial-validation claim.

## Exit criteria

The product is not v1.0 complete until all mandatory blockers in `PRODUCTION-READINESS.md` are closed with executed evidence. This alpha release is an honest staged delivery, not an acceptance-criteria pass.
