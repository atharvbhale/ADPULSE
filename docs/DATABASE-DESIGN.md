# Database design

## Engine strategy

- Local development default: SQLite at `data/adpulse.db`.
- Compose target: PostgreSQL 16.
- ORM: SQLAlchemy 2 declarative models.
- Schema changes: Alembic. Application import no longer runs `create_all()` or custom `ALTER TABLE` statements.

## Main tables

| Table | Purpose / important relationships |
|---|---|
| `organizations` | Tenant root. |
| `users` | Normalized unique email, PBKDF2 password hash, active flag, optional `email_verified_at`. |
| `memberships` | User-to-organisation membership and role (`owner`, `admin`, `strategist`, `viewer`); unique user/organisation pair. |
| `user_sessions` | Server-side hashed session token, CSRF-token hash, expiry and revocation time. |
| `workspaces` | Organisation-owned brand/client workspace; indexed `organization_id`, default/archive flags. |
| `ads` | Canonical ad record; belongs to one workspace; unique source/source-ad ID constraint. |
| `ad_observations` | Append-only-ish captured source observations associated with an ad. |
| `ad_media_assets` | Media metadata, random storage name, byte size, SHA-256, video/image attributes. Media bytes are currently on local disk. |
| `creative_analyses` | Versioned X-Ray result JSON, evidence, scores and model/prompt/token/retry/fallback/time provenance. |
| `analysis_jobs` | Job status/stage/timings; one active job per ad enforced with a partial unique index for `queued` and `running`. |

## Tenant ownership

`ads.workspace_id -> workspaces.id -> workspaces.organization_id` is the current ownership path. Private ad operations call `get_accessible_ad()` or use an equivalent explicit join. Analysis, media metadata/file and job status routes must not rely on sequential object IDs as permission checks.

Workspace IDs are not accepted as authoritative tenant identity. A workspace must be selected by both its ID and the current membership-derived organisation ID.

## Indexes and constraints

- Unique `users.email`.
- Unique membership `(user_id, organization_id)`.
- Unique ad `(source, source_ad_id)`.
- Unique active job `(ad_id)` where job status is `queued` or `running` (partial index).
- Lookup indexes on workspace ownership and ad/asset/job relationships.

## Migration policy

`0001_baseline` is an adoption/baseline migration. It creates missing current-schema tables and adds required columns without dropping existing tables. Legacy ads without workspaces are assigned to a new `Legacy ADPULSE workspace` organisation and default workspace. This legacy organisation is intentionally unclaimed: new users do not gain access merely by registering. A controlled, verified ownership transfer is required before an operator exposes those legacy rows to a real organisation.

The baseline migration deliberately refuses destructive downgrade. Back up before migration; rollback is restore-from-backup, not `alembic downgrade`.

## Important limitations

- The v1 baseline is a single adoption revision; future schema evolution should add narrow forward-only revisions rather than repeatedly modifying `0001_baseline` after release.
- Legacy SQLite databases were tested with a representative pre-workspace schema. PostgreSQL upgrade from a customer-owned production dataset was not run here.
- Workspace ownership and organisation scope are enforced in API code and tests; PostgreSQL row-level security is not configured.
- No billing, usage ledger, invitation table or experiment-outcome tables exist yet.
