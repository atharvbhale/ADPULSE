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
# Worker queue and analysis logs:
docker compose logs -f worker
```

5. Check `http://localhost:3000`, `http://localhost:8000/health` and `http://localhost:8000/ready`.
6. To stop without deleting data: `docker compose down`.
7. `docker compose down -v` deletes the named PostgreSQL and media volumes; it is destructive.

The API container applies `alembic upgrade head` before starting Uvicorn. The worker starts after the API is healthy and uses the same PostgreSQL database and private media volume. It polls the durable `analysis_jobs` table, claims work with a lease and recovers jobs after a worker crash once the lease expires. The API readiness endpoint requires the database connection and current revision `0001_baseline`.

## Target hosted topology (not implemented/verified)

- Static React/Vite frontend on Cloudflare Pages or equivalent.
- FastAPI API container on Railway, Render, Fly.io or another always-on platform.
- Managed PostgreSQL with PITR/backups.
- The included PostgreSQL-backed job table + separate worker is the current queue implementation. Redis/RQ or another broker remains an option if measured throughput/queue volume justifies the extra service.
- Private S3-compatible storage (Cloudflare R2 or equivalent) with signed access.
- TLS termination, WAF/proxy body-size limits, rate limiting and secret management.
- CI checks and monitored release/rollback.

Choose vendors based on regional availability, egress, persistence, compliance requirements, worker support, backup features and total cost. The currently checked-in Compose file does not contain Redis or object storage.

## Frontend/API origin

At frontend build time, set `VITE_API_URL` to the full public API base including `/api/v1`. Configure backend `ALLOWED_ORIGINS` with the exact frontend HTTPS origin. Review cookie SameSite behavior if frontend and API are on different sites; a cross-site cookie usually requires `SameSite=None; Secure=true` and correct browser credentials/CORS settings.

## Production checklist

See [Production readiness](PRODUCTION-READINESS.md). At minimum, do not launch until PostgreSQL/Docker worker recovery is verified in deployment, private object storage, rate limits, database and media restore, TLS, monitoring, live Gemini validation and a full UI build are done.
