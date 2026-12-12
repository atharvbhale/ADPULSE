# ADPULSE v1.2.0 — upgrade and deployment

## What changes

v1.2 adds bounded backend frame sampling and frame-specific AI observations while preserving the v1.1.2 analysis worker and existing JSON result storage. There is no Alembic migration for this release. The shared API request helper also now accepts absolute health/readiness URLs without incorrectly prefixing them with `/api/v1`.

## Windows PowerShell deployment

Download `ADPULSE-v1.2.0-patch.zip` and place it in the existing project root. Run the following commands. The backup is a sibling folder and does not alter Docker volumes or the database.

```powershell
$Project = "C:\Users\athar\projects\ADPULSE-v1.0.0-alpha.1-stage1"
Set-Location $Project

# Back up the current source before applying the overlay patch.
$Stamp = Get-Date -Format "yyyyMMdd-HHmmss"
$Backup = Join-Path (Split-Path $Project -Parent) "ADPULSE-source-backup-$Stamp"
robocopy $Project $Backup /E /XD .git node_modules .venv venv __pycache__ .pytest_cache /XF .env
if ($LASTEXITCODE -ge 8) { throw "Source backup failed. Do not continue." }

# Apply only the files changed in v1.2.0.
$Patch = Join-Path $Project "ADPULSE-v1.2.0-patch.zip"
if (-not (Test-Path $Patch)) { throw "Place ADPULSE-v1.2.0-patch.zip in the project root first." }
Expand-Archive -LiteralPath $Patch -DestinationPath $Project -Force

# Rebuild the application images.
docker compose build api worker frontend

# Recreate app containers without touching the database or named volumes.
docker compose up -d --no-deps api frontend
docker compose up -d --no-deps worker

docker compose ps
Invoke-RestMethod "http://localhost:8000/ready" | ConvertTo-Json -Depth 4
```

Robocopy exit codes 0–7 indicate successful copy outcomes; codes 8 or higher indicate a copy failure.

## Verification checklist

1. Confirm `api`, `worker`, `frontend` and `db` containers are running.
2. Confirm `/ready` returns `status: ready`.
3. Upload or select a video creative and run a new X-Ray. Previously saved analyses are not retroactively enriched.
4. Inspect `frame_extraction.status`, `frame_count` and `timestamps_seconds` in the newly saved result.
5. Confirm frame observation IDs match the extraction manifest and their timestamps align with the original media.
6. Select storyboard items and confirm the original video seeks to the corresponding timestamp.
7. Confirm the Creative X-Ray score ring remains circular at desktop and narrow viewport widths.
8. If extraction fails, inspect the saved limitation; the original source video and prior analyses must remain intact.

## Rollback

Restore the prior application source files from the backup folder and rebuild the app images. No database downgrade is required because v1.2 does not change database tables. Do not run `docker compose down -v`, remove named volumes, or reset PostgreSQL.
