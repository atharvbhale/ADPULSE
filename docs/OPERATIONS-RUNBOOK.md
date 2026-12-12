# Operations runbook

## Health checks

- `GET /health`: process liveness.
- `GET /ready`: database connectivity and Alembic revision check.
- Compose API logs: `docker compose logs --tail=200 api`.
- Worker logs: `docker compose logs --tail=200 worker`.
- Worker process: `python -m app.worker` (run with the backend environment and the same `DATABASE_URL`, `MEDIA_DIR` and Gemini key as the API).

## Common failures

### API not ready

1. Check PostgreSQL container/service health and `DATABASE_URL` secret wiring.
2. Check API logs for migration failure by exception type/message; never paste credentials.
3. Run `python -m alembic current` inside a controlled maintenance context.
4. Do not manually edit `alembic_version` to bypass migration errors.

### Gemini analysis returns 503

- Confirm `GEMINI_API_KEY` exists in backend environment only.
- Confirm `GEMINI_MODEL` is a supported model for the API project.
- Do not expose the key in logs/screenshots. A missing key should block live analysis but must not block account access.

### Gemini analysis returns 502

- Check provider availability/quota and model lifecycle.
- Review request ID and safe error type. Avoid logging ad copy, transcript or provider request contents.
- Retry only after the cause is understood; analysis costs can be incurred on retry.

### Analysis job stuck or lost

1. Check `docker compose ps worker` and inspect `docker compose logs --tail=200 worker`.
2. Check the job status through `GET /api/v1/ads/analysis-jobs/{job_id}`. A queued job waits until a worker is running.
3. Jobs are stored in PostgreSQL with the original validated request payload. A worker claim has a lease (default 30 minutes) renewed by heartbeat. After a worker process dies, a replacement worker can reclaim the job when the lease expires.
4. The worker makes up to three crash-recovery attempts by default. After the limit, the job moves to `failed`; submit a new analysis after investigating.
5. If a result was committed before a worker crash, the `analysis_job_id` unique link lets the replacement worker mark that job complete without making a duplicate analysis.
6. Legacy queued/running jobs from before request-payload persistence are intentionally failed by the adoption migration. They cannot be replayed safely; submit a new analysis.

The SQLite worker lease tests pass. PostgreSQL `SKIP LOCKED`, Docker process restarts and production multi-worker concurrency have not yet been executed in this environment.

### Media file missing

Confirm `MEDIA_DIR` points to the persistent volume and file is present by storage hash/name. Re-upload from authorized source if file is genuinely lost. Do not make private media publicly accessible to work around storage issues.

## Incident handling

1. Restrict affected route/service if customer data exposure is suspected.
2. Preserve redacted request metadata, timestamps and relevant logs.
3. Revoke impacted user sessions; rotate credentials if a secret may have leaked.
4. Assess organisation scope, affected records and media volume separately.
5. Notify the appropriate security/operations owner and follow customer/legal notification obligations.
6. Restore from backup only after verifying integrity and isolation.

## Current operations gaps

No alerting, error-reporting integration, audit trail, on-call rotation, rate limiting, automated backups or production deployment exists in this stage. Job cancellation and a dedicated dead-letter inspection UI are also not implemented.
