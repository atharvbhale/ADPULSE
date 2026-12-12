# ADPULSE deployment preparation

This work is isolated on the `deployment` branch. The `main` branch has not been modified or merged. No cloud account, VM, bucket, DNS record or Pages environment has been provisioned, so this is prepared deployment infrastructure rather than a live deployment.

## Existing application architecture

- React 19 + TypeScript + Vite frontend.
- FastAPI backend, PostgreSQL, SQLAlchemy and Alembic.
- Separate DB-polling worker using row locks, job leases, heartbeats and retry/recovery logic.
- Gemini-powered creative analysis.
- Uploaded image/video media, including historical analysis asset versions.
- n8n webhook workflow integrating Apify, Gemini and Gotenberg.

Redis is not a dependency of the current Compose architecture. The worker polls PostgreSQL directly.

## Changes implemented on this branch

1. **Durable media adapter:** local filesystem for development; private S3-compatible storage for production (R2-compatible). The database keeps the same media object keys and no schema migration is needed for the new backend.
2. **Authenticated media delivery:** current and historical media routes stream through the API; private objects are never made public. HTTP byte-range requests are supported so video playback remains seekable.
3. **Analysis compatibility:** S3 media is materialized in a local temp cache when ffprobe/Gemini require a filesystem path.
4. **Safe media migration:** `backend/scripts/migrate_media_to_s3.py` verifies each local asset against database byte size and SHA-256, uploads under the same key, verifies the remote object and never deletes source files.
5. **One-off schema migration:** API container startup no longer runs Alembic. Compose starts a one-shot `migrate` service and API waits for its successful completion.
6. **Same-origin mobile auth:** Cloudflare Pages Functions forward `/api/*`, `/health` and `/ready` to the HTTPS API origin. The backend requires a private shared secret for application traffic; the browser stores its secure HttpOnly session cookie on the Pages origin. This avoids relying on third-party cookies across different domains.
7. **Production validation:** production settings require HTTPS, secure cookies, explicit HTTPS allowed origins, the private Pages proxy secret and private S3 storage. Local development still defaults to filesystem media.
8. **Oracle deployment overlay:** optional Caddy HTTPS reverse proxy, API host and n8n host, while Pages serves the frontend. PostgreSQL, API and n8n's direct port remain private/loopback-bound; Gotenberg is internal-only.
9. **n8n protection:** the Oracle runbook describes setting a Header Auth credential on the workflow's inbound Webhook node before activating it, to prevent anonymous use of Apify/Gemini resources.
10. **CI:** backend tests, module compilation, Compose validation, Oracle overlay validation, ARM64 image-manifest checks, backend container build, Pages proxy tests and frontend build.

## Target deployment shape

- **Frontend:** existing Cloudflare Pages project, configured with root `frontend`, build command `npm run build`, output `dist`, and `VITE_API_URL=/api/v1`.
- **API:** FastAPI container on an Oracle ARM64 VM, behind Caddy HTTPS and only reachable for application requests through the Pages Function shared-secret proxy.
- **Worker:** always-running Compose worker on the same VM, preserving current database polling and leases.
- **Database:** PostgreSQL container on private Compose networking, with external backups/restores to be configured.
- **Media:** private Cloudflare R2 bucket, using S3 credentials only on the API/worker backend.
- **Automation:** n8n editor bound to host loopback, a single Caddy-exposed POST webhook path protected by Header Auth, and Gotenberg private to the Compose network.

Oracle Always Free capacity is a low-cost demo target, not an availability guarantee. Capacity may be unavailable and idle instances may be reclaimed; a single VM is a single point of failure. There is no guaranteed zero-cost production SLA.

## Verification status

- [x] Created isolated `deployment` branch from `main`.
- [x] Added deployment audit and operator runbooks.
- [x] Added private S3-compatible media storage while retaining local development storage.
- [x] Updated media upload, authenticated preview, historical playback and HTTP byte-range behavior.
- [x] Added integrity-checked local-media-to-object-storage migration utility.
- [x] Separated Alembic migrations from API startup; added a one-off Compose migration service.
- [x] Added Pages same-origin proxy and production backend shared-secret enforcement.
- [x] Fixed frontend health/readiness URL routing for the Pages proxy.
- [x] Added Oracle Caddy overlay, API/n8n hostnames and production env template.
- [x] Added n8n webhook-only public route, loopback-only editor access, and mandatory Header Auth setup before activation.
- [x] Pinned the n8n container to the latest 1.x patch line (1.123.106) rather than taking an untested major-version jump.
- [x] Backend test suite recorded 102 passed, 1 skipped (optional video fixture missing).
- [x] Compose base and Oracle overlay passed CI config validation.
- [x] Caddy's exact API + webhook-only route configuration passed CI validation.
- [x] CI confirmed ARM64 manifests for PostgreSQL, n8n 1.123.106, Gotenberg and Caddy.
- [x] Backend container image build passed.
- [x] Cloudflare Pages proxy tests passed (3/3).
- [x] Frontend TypeScript/Vite production build passed.
- [ ] Build the backend image and test runtime natively on an actual Oracle ARM64 VM; cross-building under QEMU was omitted because it is a slow emulation check, while all Compose base-image ARM64 manifests are verified.
- [ ] Test Docker build and runtime on an actual Oracle ARM64 VM.
- [ ] Provision OCI VM, R2 bucket, DNS, Pages variables/secrets and API/worker secrets.
- [ ] Restore/seed production data if needed; migrate existing media before traffic cutover.
- [ ] Verify real desktop/mobile login, image/video upload and seeking, analysis worker, historical media, n8n authenticated webhook, Gotenberg PDF output and database/media restoration.
- [ ] Open a reviewable PR; do not merge automatically.

## Release rule

Do not merge this branch into `main` until CI is green, cloud integration tests have passed and the owner has reviewed the deployment. Keep secrets out of Git and do not delete local database/media volumes until production restore and verification are complete.
