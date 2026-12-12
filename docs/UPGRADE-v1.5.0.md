# ADPULSE v1.5.0 — Safe upgrade guide

This release adds the Alembic migration `0002_workflow_records`. It adds workflow tables, adds `ads.organization_id` where required, backfills the organisation from each ad's workspace, and changes external-ad identity to be organisation-scoped. Do not deploy this migration to an existing database without a fresh backup and a restore test.

## Before replacing source files

1. Stop work that is uploading or analysing new creatives.
2. Keep the existing `.env` file private and preserve it; do not replace it with `.env.example`.
3. Use the same Compose project directory/name so the existing named PostgreSQL and media volumes are reused.
4. Take a new PostgreSQL custom-format dump and copy the media volume to a separate host backup directory. Verify `pg_restore -l` and perform a restore into a separate scratch database.
5. Keep the previous source folder or Git commit as a rollback reference.

Compose service names in this project are `db`, `api`, `worker`, and `frontend` (the database service is **not** named `postgres`).

## Preserve local state

The source archive intentionally excludes `.env`, actual database files, runtime data, actual media files, `.venv`, `node_modules` and build artifacts. Do not extract the archive over `.env`, `data/` or `media/` indiscriminately. Copy the application source folders/files from the archive while preserving the existing `.env`, data and media locations.

## Apply on Windows PowerShell

After extracting the ZIP to a temporary folder, compare its contents with your project. Then copy only the source files/directories, preserving local config/state. Example (adjust `$Extracted` to the directory where the ZIP was extracted):

```powershell
$Project = "C:\Users\athar\projects\ADPULSE-v1.0.0-alpha.1-stage1"
$Extracted = "C:\Users\athar\Downloads\ADPULSE-v1.5.0-extracted"

# Preserve .env, data and media. Copy source directories only.
foreach ($Dir in @("backend", "frontend", "migrations", "evaluation", "docs")) {
    if (Test-Path (Join-Path $Extracted $Dir)) {
        robocopy (Join-Path $Extracted $Dir) (Join-Path $Project $Dir) /E /XF .env *.db *.sqlite *.db-shm *.db-wal *.bak
        if ($LASTEXITCODE -ge 8) { throw "Copy failed for $Dir" }
    }
}

# Copy root application/config templates, excluding secrets and local state.
foreach ($File in @("README.md", "DEPLOYMENT.md", "PATCH-MANIFEST.txt", "alembic.ini", "docker-compose.yml", "pyproject.toml", "requirements.txt")) {
    Copy-Item (Join-Path $Extracted $File) (Join-Path $Project $File) -Force
}
```

Review `docker-compose.yml`, `backend/Dockerfile`, `.env.example` and current `.env` compatibility before starting. Do not copy `.env.example` over `.env`.

## Run migration through normal API startup

The API container command runs `alembic upgrade head` before Uvicorn. After fresh backups and successful restore testing:

```powershell
Set-Location $Project
docker compose config --services
docker compose up --build -d
docker compose ps
Invoke-RestMethod http://localhost:8000/ready
```

The migration is additive and does not intentionally drop legacy analysis JSON or old media. Still, its PostgreSQL execution must be verified against a restored scratch copy before production use. Do not treat a successful container start as a substitute for checking migration rows and workflow CRUD.

## Acceptance checks

- API and worker are healthy/running.
- `/ready` returns `status=ready` and the current Alembic head(s).
- Existing users can log in.
- Existing workspaces, ads, analysis JSON and media are visible.
- An existing analysis opens its original asset version.
- Product facts can be created/listed/deleted for a selected brand/workspace.
- A review can be recorded; an accepted/edited finding can create an opportunity.
- An experiment can be created, assigned variants, and receive a manual result and learning.
- CSV import rejects invalid rows without partial insertion.
- Organisation A cannot read or mutate Organisation B's records.
- Frontend production build succeeds and the browser workflow is tested.

## Rollback

Do not attempt a destructive migration downgrade on the only database. Keep the pre-upgrade database and media backup plus the prior source tree. If the migration or acceptance checks fail, stop the app containers (not the volumes), preserve logs, and restore the pre-upgrade backup only through a reviewed recovery plan. Never use `docker compose down -v`, `docker volume rm`, Docker volume pruning or database reset commands.
