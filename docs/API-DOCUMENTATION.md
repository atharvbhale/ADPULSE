# API documentation — Stage 1

Base path: `/api/v1`. API docs at `/docs` in a development deployment.

## Authentication

| Method + route | Purpose | Access |
|---|---|---|
| `POST /auth/register` | Create user, organisation, owner membership and default workspace. Returns a session cookie and `X-CSRF-Token`. | Public; rate limiting not yet implemented. |
| `POST /auth/login` | Create new server-side session after password validation. | Public; rate limiting not yet implemented. |
| `POST /auth/logout` | Revoke current session and clear cookie. | Authenticated; cookie requests require CSRF. |
| `GET /auth/me` | Return current user, organisation and role. | Authenticated. |
| `GET /auth/csrf` | Rotate and return CSRF token. | Authenticated. |

Cookie name defaults to `adpulse_session`; it is HttpOnly. `SESSION_COOKIE_SECURE` defaults false for local development and is required true when `ENVIRONMENT=production`.

For cookie-authenticated `POST`, `PUT`, `PATCH` and `DELETE` requests, send `X-CSRF-Token` from the latest response header. `frontend/src/lib/api.ts` handles this automatically. The backend helper can read a bearer token if one is provisioned internally; this stage does not expose a bearer-token issuance endpoint or OAuth/JWT flow.

## Workspaces

| Method + route | Purpose | Permission |
|---|---|---|
| `GET /workspaces` | List non-archived workspaces in current organisation. | Any member. |
| `POST /workspaces` | Create workspace. | Owner/admin/strategist. |
| `PATCH /workspaces/{id}` | Update workspace. | Owner/admin/strategist. |
| `DELETE /workspaces/{id}` | Archive non-default workspace and move its ads to default workspace. | Owner/admin. |

## Ads and imports

| Method + route | Purpose | Permission |
|---|---|---|
| `POST /ads` | Ingest an ad and append an observation. | Owner/admin/strategist. |
| `GET /ads?workspace_id=N&limit=N` | List ads in the current organisation, optionally filtered by workspace. | Any member. |
| `PATCH /ads/{id}` | Update manually captured ad fields and append observation. | Owner/admin/strategist. |
| `POST /imports/meta/url` | Validate and save a Meta Ad Library URL; optionally enrich from the official Meta Graph API when a server-side token is configured. Does not scrape Meta pages or automatically download media. | Owner/admin/strategist. |

The import response includes `metadata_status` (`imported`, `not_available`, or `not_configured`) and `capture_status` (`manual_capture_required`). Official API coverage is limited; a link can be saved even when the API cannot resolve it. See [Meta import](META-IMPORT.md) for setup and limitations.

## Media and analysis

| Method + route | Purpose | Permission |
|---|---|---|
| `POST /ads/{id}/media` | Upload image or MP4; returns media metadata. | Owner/admin/strategist. |
| `GET /ads/{id}/media` | Read latest media metadata. | Any member in owning org. |
| `GET /ads/{id}/media/file` | Stream latest uploaded asset. | Any member in owning org. |
| `POST /ads/{id}/analysis-jobs` | Persist the validated request payload and create/reuse one active job for an ad. Returns `202`. Requires Gemini key and a running worker for execution. | Owner/admin/strategist. |
| `GET /ads/analysis-jobs/{job_id}` | Poll job state and final analysis ID. | Member of job's owning org. |
| `GET /ads/{id}/analyses?limit=N` | Read persisted analysis history. | Any member in owning org. |
| `POST /ads/{id}/analyze` | Synchronous compatibility endpoint. Requires Gemini key. | Owner/admin/strategist. |

### Durable job lifecycle

The API writes the full `AnalyzeRequest` to `analysis_jobs` before returning. The independent `python -m app.worker` process claims queued jobs using PostgreSQL row locks (`SKIP LOCKED`) and an expiring lease. A heartbeat extends active leases. After a worker crash, another worker can reclaim expired work up to `ADPULSE_JOB_MAX_ATTEMPTS`; the result is linked uniquely to the job so a crash after result persistence does not create a duplicate analysis. The worker is a separate service in Docker Compose. SQLite tests cover lease recovery; PostgreSQL/Docker restart and concurrency behavior remain unverified in this release.

## System

- `GET /health`: process liveness only; does not imply database readiness.
- `GET /ready`: database connectivity plus required Alembic revision check.

## Tenant semantics

Tenant organisation identity is derived from the authenticated server-side membership. An API-supplied `workspace_id` is only a requested workspace and must belong to that organisation. Foreign or unknown ad/workspace/job/media objects return `404` where appropriate.

## Errors

- `401`: missing, expired, revoked or invalid session.
- `403`: role restriction or CSRF failure.
- `404`: record absent or outside current organisation.
- `409`: conflicting workspace/source/job state or media validation state.
- `413`: configured media size/dimension limit exceeded.
- `415`: unsupported or invalid media type/signature.
- `422`: invalid payload.
- `502`: Gemini provider/output processing failed.
- `503`: Gemini not configured or database/migration readiness failure.

This document describes current route coverage, not an OpenAPI guarantee for all future versions. Inspect the running `/openapi.json` for exact response schemas.

## v1.5.0 persisted creative workflow API

All workflow routes are mounted under `/api/v1/workflow` and require the authenticated organisation context. Workspace/analysis identifiers are checked against the caller's organisation.

| Method | Path | Purpose |
|---|---|---|
| GET, POST | `/product-facts` | List/create product facts by workspace and optional brand name |
| DELETE | `/product-facts/{fact_id}` | Delete a workspace-owned fact |
| GET, POST | `/reviews` | List/create evidence review decisions |
| GET, POST | `/opportunities` | List/create opportunities from reviewed evidence |
| GET, POST | `/experiments` | List/create experiments |
| PATCH | `/experiments/{experiment_id}` | Update experiment status and editable fields |
| POST | `/experiments/{experiment_id}/variants` | Add a control or test variant |
| GET, POST | `/experiments/{experiment_id}/results` | List/create observed metric values |
| POST | `/experiments/{experiment_id}/results/import` | Upload bounded CSV result observations |
| GET, POST | `/learnings` | List/create workspace learning notes |

CSV import accepts UTF-8 CSV and enforces upload/row limits and row validation. Result records are observations supplied by a user; the API does not calculate statistical significance or declare a winning variant.
