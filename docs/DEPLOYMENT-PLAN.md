# ADPULSE deployment preparation

This branch is intentionally isolated from `main`. It records verified deployment findings and requirements. No cloud resources have been created and no public deployment has been performed.

## Verified repository architecture

- React 19 + TypeScript + Vite frontend; `VITE_API_URL` is embedded at frontend build time.
- FastAPI backend with PostgreSQL/SQLAlchemy and Alembic migrations.
- A separate database-polling worker. It claims jobs with `FOR UPDATE SKIP LOCKED`, heartbeats leases and recovers expired jobs.
- Gemini-powered analysis.
- Uploaded image/video assets are written to `MEDIA_DIR`; API and worker both mount the same local Docker volume in Compose.
- n8n and Gotenberg are separate Compose services. Gotenberg is wired into the n8n container; it is not currently a standalone FastAPI PDF endpoint based on the inspected routes.
- The checked-in Compose stack does not include Redis. Do not add Redis as a deployment dependency unless the application is deliberately refactored to use it.

## Deployment blockers and design decisions

1. **Persistent worker:** the worker polls every few seconds. It needs an always-running worker service or a deliberate event/job-triggered redesign. A scale-to-zero API or run-to-completion job is not a drop-in replacement.
2. **Persistent media:** upload, media serving, analysis and historical analysis media all read/write `settings.media_dir`. Replace this with a storage adapter (local filesystem for development, S3-compatible object storage for production) and preserve authenticated access and historical asset identity. Do not expose a public bucket.
3. **Database migrations:** the backend Dockerfile currently runs `alembic upgrade head` as part of API container startup. For a multi-replica deployment, move migrations to a one-off release step to avoid concurrent migration races. Verify the migration head and PostgreSQL behavior before cutover.
4. **Authentication:** frontend requests use `credentials: 'include'` and send the CSRF header. Production config must use HTTPS, secure cookies, exact `ALLOWED_ORIGINS`, credentialed CORS and a browser-tested SameSite/domain setup. Separate Pages and API domains may be treated as third-party cookies by browsers; prefer same-site custom subdomains or a same-origin proxy where possible.
5. **Frontend:** set `VITE_API_URL` to the permanent API base URL including `/api/v1` at build time. A localhost value will break remote users.
6. **n8n/Gotenberg:** these are present in Compose for automation. Decide whether public production automation is in scope; if yes, deploy and secure them separately with persistent n8n data and a secret encryption key. Do not assume a free serverless API automatically hosts them.
7. **Secrets:** keep Gemini, Meta, database, object-storage and n8n secrets in platform secret stores. Never commit `.env`.

## Hosting shape to evaluate

- Frontend: existing Cloudflare Pages deployment.
- API: a container host with HTTPS, configurable health checks, request/body limits and environment secrets.
- Database: managed PostgreSQL with backups and a tested restore path.
- Worker: persistent worker process with controlled concurrency and graceful shutdown.
- Media: private S3-compatible object storage, using authenticated API access or short-lived signed URLs.
- n8n/Gotenberg: separate services only if those automations are part of the public product scope.

Provider selection must account for region, worker uptime, persistent storage, egress, backups, free-tier sleep/quotas and billing requirements. A ₹0/month deployment cannot be guaranteed for continuous worker availability and production-grade persistence.

## Required end-to-end tests

- Register, log in, refresh session and log out from the deployed frontend origin.
- Verify cookie acceptance and CSRF-protected writes in current desktop and mobile browsers.
- Upload image and MP4; retrieve both through authenticated media endpoints.
- Start analysis; confirm worker claims, heartbeats, completes and recovers a deliberately interrupted job.
- Confirm historical analysis still retrieves the exact media asset version.
- Validate Gemini calls, API limits/timeouts, n8n webhooks and Gotenberg only if enabled.
- Run Alembic migration once, verify `/ready`, and test database/media backup restoration.

## Status

- [x] Created isolated `deployment` branch from `main`.
- [x] Added this deployment audit document.
- [x] Verified worker, auth, media, Docker Compose and frontend API configuration paths.
- [x] Implement optional private S3-compatible object-storage adapter; local filesystem remains available for development.
- [x] Route uploads, authenticated previews and historical media retrieval through the storage adapter; materialize cloud objects locally only for ffprobe/Gemini processing.
- [x] Add an integrity-checked utility to migrate existing local media to object storage without deleting source files.
- [x] Separate Alembic migration execution from API container startup; Compose runs a one-off migration service before the API.
- [x] Add local storage adapter tests.
- [ ] Execute automated tests and container builds; current branch has not yet been run in a real environment.
- [ ] Add provider-specific deployment manifests/configuration.
- [ ] Deploy infrastructure and verify mobile + desktop end-to-end behavior before opening a reviewable PR.

Do not merge this branch into `main` until the deployment changes have been tested and reviewed.