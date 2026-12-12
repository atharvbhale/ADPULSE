# ADPULSE v1.6.0 — Safe upgrade guide

## Upgrade scope

This is a code, dashboard and n8n workflow update. It adds **no database schema migration**. Existing migrations remain unchanged. The Compose project name, `.env`, PostgreSQL volume, media volume and n8n volume must be preserved.

## Before applying

1. Stop active uploads and analysis jobs.
2. Keep a copy of the existing source folder and the private `.env` file.
3. For any valued installation, take a fresh PostgreSQL backup and preserve the media volume before changing application code.
4. Extract the release ZIP to a new temporary folder. Do not extract over `.env`, `data/`, `media/`, or Docker volumes.

## Windows PowerShell

Adjust `$Project` and `$Extracted` to your folders:

```powershell
$Project = "C:\Users\athar\projects\ADPULSE-v1.5.0-N8N-SUBMISSION"
$Extracted = "C:\Users\athar\Downloads\ADPULSE-v1.6.0-extracted"
Set-Location $Project

# Preserve an independent source rollback copy; the current .env is excluded.
$Stamp = Get-Date -Format "yyyyMMdd-HHmmss"
$Backup = Join-Path (Split-Path $Project -Parent) "ADPULSE-v1.5.0-source-backup-$Stamp"
robocopy $Project $Backup /E /XD .git node_modules .venv venv __pycache__ .pytest_cache frontend\node_modules frontend\dist /XF .env *.db *.sqlite *.db-shm *.db-wal *.log *.bak
if ($LASTEXITCODE -ge 8) { throw "Source backup failed. Stop here." }

# Copy source folders, preserving local configuration and runtime data.
foreach ($Dir in @("backend", "frontend", "migrations", "evaluation", "docs", "n8n")) {
    if (Test-Path (Join-Path $Extracted $Dir)) {
        robocopy (Join-Path $Extracted $Dir) (Join-Path $Project $Dir) /E /XF .env *.db *.sqlite *.db-shm *.db-wal *.log *.bak *.tsbuildinfo
        if ($LASTEXITCODE -ge 8) { throw "Copy failed for $Dir" }
    }
}

foreach ($File in @("README.md", "DEPLOYMENT.md", "PATCH-MANIFEST.txt", "PACKAGE-INFO.txt", "alembic.ini", "docker-compose.yml", "pyproject.toml", "requirements.txt", ".env.example")) {
    if (Test-Path (Join-Path $Extracted $File)) {
        Copy-Item (Join-Path $Extracted $File) (Join-Path $Project $File) -Force
    }
}

# Confirm the current private environment file remains present.
if (!(Test-Path .env)) { throw ".env is missing. Restore the private copy before continuing." }

# Check Compose interpolation and service names before rebuilding.
docker compose config --services

docker compose build api worker frontend

# Recreate only application services. This does not remove volumes.
docker compose up -d --no-deps api worker frontend

# n8n and Gotenberg services can be kept running; recreate n8n only if its Compose
# environment/port binding changed. Never run 'docker compose down -v'.
docker compose up -d n8n gotenberg

docker compose ps
Invoke-RestMethod http://localhost:8000/ready | ConvertTo-Json -Depth 4
```

This release does not require `alembic upgrade head` beyond the normal API startup behaviour, because it adds no migration. Confirm `/ready` reports `ready` and the expected current migration heads.

## Import the n8n workflow

1. Open `http://localhost:5678` and sign in to your local n8n owner account.
2. Import `n8n/workflows/adpulse-apify-gemini-report.json`.
3. In **Start Apify Run**, **Wait for Actor Completion**, and **Get Apify Dataset Items**, select your existing Apify Header Auth credential. It must send header name `Authorization` and value `Bearer <your Apify token>`.
4. In **Gemini Intelligence**, select a Gemini Header Auth credential. It must send header name `x-goog-api-key` and value `<your Gemini API key>`.
5. Confirm the Gemini model ID in the `Gemini Intelligence` node URL is enabled for your Google AI Studio key. The release pins `gemini-3.8-flash` in the node rather than exposing container environment variables to workflow expressions. Change the URL deliberately if you select another supported model.
6. Save, execute a small test request, inspect the execution, and only then activate the workflow.

Do not paste credentials into workflow JSON, screenshots, Loom recordings or chat. The workflow's Apify actor is explicitly `laptime~facebook-ad-library-scraper`; its input payload matches the Laptime schema used in this project.

## Test webhook

Use the n8n **test URL** before activation:

```powershell
$Body = @{
  sourceLabel = "MySivi India competitor research"
  limit = 5
  actorInput = @{
    searchQueries = @("MySivi")
    country = "IN"
    activeStatus = "active"
    adType = "all"
    mediaType = "all"
    sortBy = "relevance"
  }
} | ConvertTo-Json -Depth 8

Invoke-WebRequest `
  -Method Post `
  -Uri "http://localhost:5678/webhook-test/adpulse-creative-intelligence" `
  -ContentType "application/json" `
  -Body $Body `
  -OutFile "$HOME\Downloads\adpulse-mysivi-report.pdf"
```

Open the PDF and inspect the source records, analysis mode, evidence gaps and report caveats. A successful fallback PDF may contain zero records if collection fails; this is intentional and must not be presented as a successful competitor scan.

## Rollback

Restore application source from the backup folder, keeping `.env`, `data/`, `media/` and all named Docker volumes untouched. Rebuild the previous application images. To roll back n8n, import the previously exported workflow JSON. No database downgrade is needed for v1.6.0.

## Do not do this

- Do not run `docker compose down -v`.
- Do not delete or prune Docker volumes.
- Do not replace `.env` with `.env.example`.
- Do not upload credentials or database/media backups in the submission ZIP.
- Do not expose the n8n editor or unauthenticated webhook to the public internet.
