# Backup and restore procedure

## Current state

No automated backup provider or restore drill is configured. The application currently needs both the relational database and the `MEDIA_DIR` volume to restore a coherent workspace. Object storage is not implemented.

## Before migration or release

1. Stop writes or place the API into maintenance mode.
2. Take a PostgreSQL backup using the provider's supported consistent backup/snapshot process (or a SQLite file backup after closing writers).
3. Copy the full media directory and preserve file metadata.
4. Record database revision (`alembic current`) and a checksum/manifest of media backups.
5. Verify backup access is restricted and encrypted.

## PostgreSQL example

```bash
pg_dump --format=custom --no-owner --file=adpulse-before-release.dump "$DATABASE_URL"
pg_restore --list adpulse-before-release.dump
```

Restore into a new isolated database first:

```bash
createdb adpulse_restore_check
pg_restore --clean --if-exists --no-owner --dbname=adpulse_restore_check adpulse-before-release.dump
```

Configure the restored API to use the restored database and the matching media volume. Verify `alembic current`, `/ready`, login, workspace list, media preview and historical analyses before directing traffic.

## SQLite local development

Stop the API and copy `data/adpulse.db` along with `media/`. Do not copy a live SQLite database while writes are in progress unless using a consistent SQLite backup method. Test restore by pointing `DATABASE_URL` at a separate restored copy.

## Recovery limitations

- There is no backup scheduler, retention policy, PITR configuration or automated consistency check in this repository.
- There is no signed object-storage manifest because media remains on local disk.
- The baseline Alembic revision is deliberately irreversible. To roll back a failed adoption migration, restore the pre-migration database and matching media backup.
