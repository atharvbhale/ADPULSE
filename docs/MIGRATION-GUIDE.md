# Migration guide — Stage 1 baseline

## Before upgrading any existing SQLite installation

1. Stop the application and all writers.
2. Back up the SQLite database file and the entire `MEDIA_DIR` separately.
3. Copy the original DB/media to a test environment and rehearse first.
4. Install the updated requirements, including Alembic.
5. Set `DATABASE_URL` to the intended existing SQLite path.
6. Run `python -m alembic upgrade head` from the repository root.
7. Run `python -m alembic current` and confirm `0001_baseline (head)`.
8. Start API and verify `/ready`, login, workspace list, ads, media metadata/file and historical analyses.

## Legacy ownership behavior

Pre-existing ads without a workspace are assigned to a new `Legacy ADPULSE workspace` organisation and default workspace. If existing workspace rows have no organisation, those are assigned to the same legacy organisation. This keeps the data from being accidentally visible to a newly registered tenant.

**Do not use the legacy data as customer data until an authorised operator has verified its owner and completed a reviewed ownership transfer.** There is no self-service claim flow in this stage.

## PostgreSQL

Fresh PostgreSQL schema creation is included in Alembic metadata setup, but a real upgrade from an existing customer PostgreSQL database was not executed during this pass. Rehearse against a current backup and inspect migration output before production.

## Rollback

`0001_baseline` intentionally raises on downgrade rather than attempting an unsafe destructive rollback. Restore the pre-migration database and matching media backup. Do not edit Alembic revision rows by hand.
