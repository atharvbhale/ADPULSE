# Deployment guide

## Current deployment status

No public deployment has been performed or verified. This guide describes a reproducible local Compose launch and a target production topology; it is not evidence of 24/7 hosting.

## Local Compose

1. Install Docker Desktop or Docker Engine with Compose v2 and start the daemon.
2. Copy `.env.example` to `.env`.
3. Set `POSTGRES_PASSWORD` to a strong unique local password. Add `GEMINI_API_KEY` only if you want live analysis. Do not commit `.env`.
4. Run:

```bash
docker compose up --build -d
docker compose ps
docker compose logs -f api
# In another terminal, follow durable analysis worker logs:
docker compose logs -f worker
```

5. Check `http://localhost:3000`, `http://localhost:8000/health` and `http://localhost:8000/ready`.
6. To stop without deleting data: `docker compose down`.
7. `docker compose down -v` deletes the named PostgreSQL and media volumes; it is destructive.

`docker compose up --build -d` starts the one-off `migrate` service after PostgreSQL is healthy. The API starts only after that service exits successfully. The API container itself does not run migrations at startup; this avoids multiple API replicas racing to upgrade the schema. The readiness endpoint checks the database connection and the current Alembic head.

## Production environment configuration (not deployed/verified)

Set these in the API and worker platform secret/config stores:

```dotenv
ENVIRONMENT=production
SESSION_COOKIE_SECURE=true
SESSION_COOKIE_SAMESITE=lax
ALLOWED_ORIGINS=https://your-actual-pages-domain.example
PROXY_SHARED_SECRET=generate-a-random-value-at-least-32-characters
MEDIA_STORAGE_BACKEND=s3
S3_ENDPOINT_URL=https://YOUR_ACCOUNT_ID.r2.cloudflarestorage.com
S3_BUCKET=your-private-bucket
S3_ACCESS_KEY_ID=your-r2-access-key
S3_SECRET_ACCESS_KEY=your-r2-secret-key
S3_REGION=auto
S3_PREFIX=adpulse-media
DATABASE_URL=postgresql+psycopg://...
GEMINI_API_KEY=...
```

Use the exact deployed Pages origin. The checked-in Pages Functions proxy forwards `/api/*`, `/health` and `/ready` to the API origin, so the browser talks only to its own Pages origin. This avoids third-party-cookie blocking on mobile browsers; use `SESSION_COOKIE_SAMESITE=lax` and `SESSION_COOKIE_SECURE=true`. Set `ADPULSE_API_ORIGIN` and `ADPULSE_PROXY_SECRET` as Cloudflare Pages production secrets/variables. Set the same random value as backend `PROXY_SHARED_SECRET`; it must be at least 32 characters. Do not expose it as a `VITE_*` variable or commit it. The backend rejects production application requests that do not carry the proxy-added header. Health and readiness remain available for platform probes.

Cloudflare Pages can deploy these Functions from a Git-integrated project or from an existing Direct Upload project using Wrangler (run Wrangler from `frontend` so it includes `functions/`). Dashboard drag-and-drop does not compile the Functions directory, and an existing Direct Upload project cannot be converted to Git integration later. The Oracle runbook documents both supported paths and a Preview deployment from the `deployment` branch. Use `frontend` as project root, `npm run build`, output `dist`, and `VITE_API_URL=/api/v1`. Configure `ADPULSE_API_ORIGIN` and secret `ADPULSE_PROXY_SECRET` in both Preview and Production environments; backend `PROXY_SHARED_SECRET` must match. Include the exact Pages Preview and Production origins in `ALLOWED_ORIGINS`. Set Functions failure behavior to fail closed. Verify deployed routes and cookies on desktop and mobile before cutover.

Cloudflare Free allows 100 MB request bodies. ADPULSE caps video files at 90 MiB in the Pages-proxy configuration to leave room for multipart framing; images remain capped separately. Pages Functions are subject to the Workers Free daily request quota, so monitor usage and consider direct-to-R2 uploads or a custom same-site API domain if usage grows.

The backend requires S3-compatible storage in `ENVIRONMENT=production`; this prevents accidentally starting a production API with ephemeral local media storage. Keep `MEDIA_STORAGE_BACKEND=local` for normal local Compose development.

## Migrate an existing local media volume to R2

Before switching an existing database to S3, copy the original media volume to a machine or persistent volume accessible to the migration command. With `DATABASE_URL` pointing at the existing database, the R2 environment variables above configured, and `ENVIRONMENT=maintenance`, run from the repository root:

```bash
python -m pip install -r requirements.txt
python backend/scripts/migrate_media_to_s3.py --source-dir ./media
```

Replace `./media` with the actual old `MEDIA_DIR`. The utility checks each local file against the database byte size and SHA-256, copies it under the same storage key, verifies the remote checksum, and does not delete source files. Resolve all reported failures before switching the API and worker to `MEDIA_STORAGE_BACKEND=s3`.

## Target hosted topology (not implemented/verified)

- Static React/Vite frontend on Cloudflare Pages or equivalent.
- FastAPI API container on Railway, Render, Fly.io or another always-on platform.
- Managed PostgreSQL with PITR/backups.
- Database-backed persistent worker service (the current code polls PostgreSQL; Redis is not a dependency).
- Private S3-compatible storage (Cloudflare R2 or equivalent) with signed access.
- TLS termination, WAF/proxy body-size limits, rate limiting and secret management.
- CI checks and monitored release/rollback.

Choose vendors based on regional availability, egress, persistence, compliance requirements, worker support, backup features and total cost. The currently checked-in Compose file does not contain Redis or object storage.

## Frontend/API origin

At frontend build time, set `VITE_API_URL=/api/v1`. Pages Functions proxy this same-origin path to the configured HTTPS API origin and also proxy `/health` and `/ready`. Configure backend `ALLOWED_ORIGINS` with the exact Pages HTTPS origin. The same-origin browser cookie is `Secure; SameSite=Lax`; the edge proxy adds a private shared header to upstream API calls.

## Production runbook and final verification

Follow [`deploy/oracle/README.md`](deploy/oracle/README.md) for the VM, DNS, Caddy, Pages Function, n8n webhook, R2 and startup steps. Keep Gotenberg private. Do not launch until the API/worker, registration, mobile login, CSRF writes, image/video upload and seeking, background analysis, historical media, n8n webhook, PDF generation, database migration, backups and restore have been verified from the real deployed hostnames.

This branch includes CI for backend tests, proxy tests, Docker Compose validation, backend image build and frontend build. A passing CI run does not substitute for a real OCI ARM64 deployment or live provider integration test.
