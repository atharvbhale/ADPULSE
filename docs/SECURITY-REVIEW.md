# Security review — Stage 1

| Finding | Baseline severity | Current status |
|---|---|---|
| Anonymous API could list/edit ads and delete workspaces | Critical | Mitigated for current routed entities with session dependency; covered by tests. |
| No tenant isolation / ownership checks | Critical | Mitigated for ads, workspaces, media, analyses and job status; cross-organisation tests pass. Review every future route. |
| Hardcoded brand-specific evidence enrichment | High integrity risk | Removed and regression-tested. |
| In-process/non-durable jobs | Critical reliability risk | API now persists the full request; a separate worker uses expiring leases, heartbeat and bounded crash recovery. SQLite tests pass; Postgres/Docker process-restart test remains outstanding. |
| Local-disk media paths | High | Access now tenant-checked, but no object-store isolation/signing/persistence. |
| No rate limiting | High | Still open. Upload and paid analysis abuse controls needed. |
| Prompt injection from ad text/OCR/transcript | Medium | Prompt marks ad content as untrusted; no adversarial test suite. |
| Upload MIME/signature/decoder/ffprobe | Medium | Existing validation retained; AV scanning, EXIF stripping and stronger probe sandbox still absent. |
| SQL injection | Low baseline | ORM and bound query patterns retained; no new finding in Stage 1 review. |
| CORS | Low baseline | Explicit origin list retained; production config rejects localhost origins. Verify exact deployed origin list. |
| Secrets / headers / audit logs | Medium/information | Gemini key remains backend-side; production secret-store use, CSP/HSTS, API audit log still required. |
| Dependency vulnerabilities | Unknown | Not freshly audited due tooling/network limits; baseline npm audit was 0 production findings. |

## Verification evidence

- Auth tests exercise anonymous denial, login/logout revocation, CSRF failure and registration validation.
- Cross-organisation tests prove denied requests for another org's ad, workspace, media metadata, analyses and jobs.
- Settings tests prove production mode rejects non-secure cookies and localhost CORS origins.
- No external penetration test or provider deployment was performed.

## Residual critical blockers

Postgres/Docker validation of worker recovery, rate limiting, private object storage, complete password recovery/email verification, production headers/TLS/proxy controls, auditing, dependency audit, malware scanning and backup/restore testing remain required. No compliance certification is claimed.
