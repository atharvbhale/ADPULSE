# System architecture — ADPULSE 1.0 alpha, Stage 1

## Context

ADPULSE is a single deployable React client and FastAPI API with organisation-scoped data. PostgreSQL is the intended shared/hosted database; SQLite is supported for local development and migration testing. Gemini is an external provider dependency for live analysis.

```mermaid
flowchart LR
  Browser[React + TypeScript client] -->|HTTPS / JSON + session cookie| API[FastAPI API]
  API --> Auth[Auth + CSRF + tenant scope]
  API --> Services[Ad / media / X-Ray services]
  Auth --> DB[(PostgreSQL or SQLite)]
  Services --> DB
  Services --> Media[(Local media volume)]
  Services --> Gemini[Google Gemini API]
  API -->|persist payload + queued job| DB
  Worker[Dedicated analysis worker] -->|claim with row lock + lease| DB
  Worker --> Services
  Browser -->|polls job state| API
```

## Request path

1. Browser registers/logs in; API creates a random opaque session token and stores only its SHA-256 hash. The browser receives an HttpOnly cookie. A separate CSRF token is delivered in `X-CSRF-Token` and stored server-side as a hash.
2. Private API dependencies validate session expiry/revocation, active user and membership. The organisation ID is derived from membership, never trusted from a client request.
3. Ad and workspace queries join through the workspace's `organization_id`. A hidden or foreign object returns `404` to avoid confirming its existence.
4. Media upload enforces a MIME allowlist, magic bytes, size checks and media decode/probe checks. The file is stored using a random name on the configured local media directory; the database stores metadata and hash.
5. The analysis service composes an untrusted-source prompt, sends copy and optional media to Gemini, validates structured output, verifies source evidence, computes subjective creative rubric scores and persists the result plus provenance metadata.
6. The API persists the complete analysis request in `analysis_jobs` and returns `202`. A separate worker claims queued jobs using a row lock (`SKIP LOCKED` on PostgreSQL), a worker ID and expiring lease. A heartbeat renews the lease while a job is active; a replacement worker can reclaim expired jobs after a process/container crash. A unique `creative_analyses.analysis_job_id` makes the result-commit/job-completion gap recoverable without creating a second result. The worker retries crash-recovered work up to a configured attempt limit. This is a PostgreSQL-backed queue for the current scale, not a Redis broker.

## Trust boundaries

- Browser input, uploaded media, captured ad copy, OCR-like text and transcripts are untrusted.
- Gemini output is untrusted until parsed, schema-validated and passed through evidence verification.
- A model label such as `model_observation` or `model_transcription_unverified` is not human verification.
- Organisation membership is the server-side boundary. Workspace selection in local storage is only a UI preference.
- Gemini keys and database credentials stay in backend environment configuration. They must never be exposed through `VITE_` variables.

## Modules

| Area | Main code |
|---|---|
| API composition / CORS / health | `backend/app/main.py` |
| Session and permission helpers | `backend/app/core/auth.py` |
| Auth routes | `backend/app/api/routes/auth.py` |
| Organisation-scoped entity access | `backend/app/services/tenant.py` |
| Ads and observations | `backend/app/api/routes/ads.py`, `backend/app/models/ad.py` |
| Workspaces | `backend/app/api/routes/workspaces.py`, `backend/app/models/workspace.py` |
| Media and X-Ray | `backend/app/api/routes/creative.py`, `backend/app/services/analyzers.py`, `backend/app/services/verification.py` |
| Migration environment | `migrations/env.py`, `migrations/versions/` |
| Durable job worker | `backend/app/worker.py`, `analysis_jobs` table, `backend/app/api/routes/creative.py` |
| Browser API/auth | `frontend/src/lib/api.ts`, `frontend/src/components/AuthScreen.tsx` |
| Main product shell | `frontend/src/pages/App.tsx` |

## Deployment topology gap

The checked-in Compose file is a local four-service scaffold (PostgreSQL, API, dedicated worker, static frontend). It has no object storage, managed TLS, CI/CD, metrics collection or error-reporting service. PostgreSQL row-lock behavior and worker restart recovery have unit/integration coverage on SQLite plus code-path support for PostgreSQL, but have not yet been exercised against a live Postgres/Docker deployment. Do not describe the current topology as highly available.
