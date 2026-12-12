# Production readiness — Stage 1 review

**Decision: Not production-ready for public customer workloads.** The code now has a tested first-pass authentication and tenant boundary, but multiple critical operational controls remain missing.

| Area | Status | Evidence / blocker |
|---|---|---|
| User auth and session revocation | Implemented; tested | PBKDF2 hashes, hashed opaque session token, expiry/revocation, CSRF check. |
| Organisation tenant scope | Implemented; tested | Cross-org tests for ads, workspaces, media, analyses and jobs. |
| Roles | Partial | Owner/admin/strategist/viewer checks exist; role-management and invitations do not. |
| Password reset / email verification | Missing | No email provider or reset-token flow. |
| Alembic migration | Initial baseline tested | Fresh SQLite and representative legacy SQLite upgrade tested; PostgreSQL customer-data migration not run. Baseline is intentionally irreversible. |
| Durable background jobs | Implemented in code; deployment verification pending | Persisted request payload, standalone worker, claim lease/heartbeat, crash reclaim, bounded attempts and one-result-per-job guard. SQLite tests pass; PostgreSQL/Docker restart and multi-worker tests remain unrun. |
| Media persistence | Partial | Local filesystem only; no R2/S3/private object storage or signed URLs. |
| Gemini structured output | Implemented; offline tests only | Parser/schema/evidence validation and retry logic exist; no live key/provider execution. |
| Token/provenance tracking | Partial | Stores returned usage metadata and prompt/model/retry/fallback/processing fields; cost remains null. |
| AI evaluation | Not run | Blank 10-ad template; no human labels or live API results. |
| Charts / X-Ray layout | Partial | Existing visuals are present; click-to-filter/evidence chart interactions and collapsible responsive panels not certified. |
| Demo workspace | Missing | No precomputed sample/demo workspace without Gemini key. |
| Rate limiting / abuse | Missing | Registration, login, upload and analysis limits need implementation. |
| CI/CD / monitoring / error reporting | Missing | No production pipeline or monitored deployment verified. |
| Backups / restore | Documentation only | No real provider backups or restore drill performed. |
| Public deployment | Not performed | No hosting credentials/provider account supplied. |
| Frontend build | Blocked | Dependency install could not reach npm registry; syntax-only transpilation passed. |
| Docker startup | Not run | Docker daemon unavailable in this environment. |

## Release gate

Do not onboard paying customers or upload sensitive customer campaigns until at minimum PostgreSQL/Docker worker-recovery verification, private object storage, rate limiting, full frontend build, fresh Python/npm dependency audits, PostgreSQL migration/restore tests, production TLS/CORS, monitoring, and AI evaluation are completed.
