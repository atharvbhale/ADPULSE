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
SESSION_COOKIE_SAMESITE=none
ALLOWED_ORIGINS=https://your-actual-pages-domain.example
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

Use the exact deployed frontend origin. `SameSite=None` is needed when the browser treats the frontend and API as cross-site; it requires Secure cookies. A custom domain with frontend and API on sibling subdomains is preferable where possible because browser third-party-cookie restrictions can still affect cross-site sessions. Verify login and refresh on mobile Safari/Chrome before launch. Never add real credentials to this example or commit them.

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

At frontend build time, set `VITE_API_URL` to the full public API base including `/api/v1`. Configure backend `ALLOWED_ORIGINS` with the exact frontend HTTPS origin. Review cookie SameSite behavior if frontend and API are on different sites; a cross-site cookie usually requires `SameSite=None; Secure=true` and correct browser credentials/CORS settings.

## Production checklist

See [Production readiness](PRODUCTION-READINESS.md). At minimum, do not launch until durable jobs, private object storage, rate limits, database and media restore, TLS, monitoring, live Gemini validation and a full UI build are done.
