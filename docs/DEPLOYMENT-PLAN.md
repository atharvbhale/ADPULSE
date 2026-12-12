# ADPULSE deployment preparation

This branch is intentionally isolated from `main`. It records the deployment plan and verified risks before changing runtime behavior.

## Current architecture observed in the repository

- React 19 + TypeScript + Vite frontend
- FastAPI backend
- PostgreSQL with Alembic migrations
- Separate database-backed worker with leases, heartbeats and retries
- Gemini-powered creative analysis
- Local filesystem media storage (`MEDIA_DIR`)
- Gotenberg PDF generation
- n8n workflow integration

## Deployment requirements

1. Keep local development working; cloud storage must be an optional production adapter.
2. Use managed PostgreSQL and run Alembic migrations as a controlled one-off release step.
3. Run the API as a stateless container.
4. Run the worker as a continuously available process or a job-consumer service with an explicit concurrency/lease strategy. Do not assume a scale-to-zero HTTP service will continuously poll the database.
5. Move uploaded media to object storage (Cloudflare R2) using an adapter that preserves existing media identifiers and access semantics. Local filesystem storage remains available for development.
6. Host Gotenberg separately and configure its URL through environment configuration.
7. Configure browser authentication for the Pages/API cross-site deployment: HTTPS-only secure cookies, SameSite=None, credentialed CORS with exact allowed origins, and CSRF protection. Verify cookie domain behavior in a real browser.
8. Keep secrets out of Git. Use platform secret stores; never commit `.env`.

## Important verification before implementation

- Trace every media write/read/download path and worker access to media.
- Inspect the complete settings model and all required environment variables.
- Confirm the current Docker build contexts and startup commands for API and worker.
- Confirm migration ordering and startup behavior; avoid running migrations concurrently from multiple replicas.
- Trace PDF generation calls and timeouts.
- Test login, CSRF-protected mutations, uploads, async analysis, worker recovery, and PDF generation from the deployed Pages origin.

## Cost and reliability

A zero-monthly-cost target is an optimization, not a guarantee. Free allowances, sleep behavior, egress, storage, CPU/memory, AI-provider usage and billing-account requirements must be checked before enabling services. Configure budgets/alerts and disable paid resources not needed for the demo.

## Current status

- [x] Created isolated `deployment` branch from `main`.
- [x] Confirmed repository is public and current GitHub connection has push permission.
- [ ] Complete code-path audit.
- [ ] Implement optional object-storage adapter.
- [ ] Add production deployment configuration.
- [ ] Validate containers and tests.
- [ ] Deploy infrastructure and run end-to-end smoke tests.
- [ ] Open reviewable pull request; do not merge automatically.