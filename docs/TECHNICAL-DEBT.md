# Technical debt register — Stage 1

| ID | Item | Priority | Status |
|---|---|---|---|
| TD-01 | Durable analysis jobs / restart recovery | P0 | Implemented: DB-persisted payloads, separate worker, leases, heartbeat, bounded crash recovery and one-result-per-job invariant. Docker/Postgres restart validation still pending. |
| TD-02 | MySivi-specific synthetic evidence path | P0 | Resolved; code and unused package removed, regression tests added. |
| TD-03 | Authentication and organisation tenant scope | P0 | Implemented for current API routes; cross-organisation tests. Role administration remains. |
| TD-04 | Alembic and removal of import-time DDL | P1 | Initial baseline added; SQLite fresh/legacy tested; PostgreSQL customer DB not tested; baseline irreversible. |
| TD-05 | Local media -> private object storage | P1 | Open. |
| TD-06 | Upload/analysis/login rate limits and abuse controls | P1 | Open. |
| TD-07 | AI usage/cost/provenance | P1 | Partial: token/provenance/time fields persisted; cost unpriced/null. |
| TD-08 | Email verification and password reset | P1 | Open. |
| TD-09 | Invitations and membership/role administration | P1 | Open. |
| TD-10 | Prompt injection adversarial testing | P1 | Open; prompt marks source content untrusted, but red-team validation absent. |
| TD-11 | Media malware scanning, EXIF stripping and probe sandbox | P1 | Open. |
| TD-12 | Frontend CI/tests/full production build | P1 | Open; TSX syntax only verified due npm registry block. |
| TD-13 | Interactive charts and adaptive X-Ray panes | P2 | Open/partial; current charts are descriptive and interactions unverified. |
| TD-14 | Split App.tsx and IntelligenceModules.tsx; add component tests | P2 | Open. |
| TD-15 | AI ten-ad human-labelled benchmark | P1 | Open; blank template only. |
| TD-16 | Demo workspace with labelled precomputed analyses | P2 | Open. |
| TD-17 | Experiment outcome CSV import and learning loop | P2 | Open. |
| TD-18 | CI/CD, monitoring, error reporting and audit log | P1 | Open. |
| TD-19 | Backup/restore automation and tested recovery | P1 | Open; docs only. |
| TD-20 | Remove unreviewed legacy test-data JSON from release | P2 | Excluded from release pending review; not used by code search. |
| TD-21 | Archive V0.x reports | P3 | Moved to `docs/history/`. |
| TD-22 | Python lint/dependency audit | P2 | Not rerun; Ruff and pip-audit unavailable in environment. |
