# ADPULSE v1.6.2 — Gemini multimodal validation hotfix

## Problem addressed

Video upload and Gemini `generateContent` requests were succeeding, but some analysis jobs were rejected by Pydantic with `ValidationError`. The prior logs recorded only the exception class and hid the failing schema path. The analyzer normalized the required creative dimensions but did not consistently normalize optional multimodal fields such as evidence references, timeline entries, transcript segments, and structured video-analysis variants.

## Changes

- Normalizes evidence references, source quotes, timestamps, confidence and limitation fields to the existing schema without inventing claims or evidence.
- Normalizes timeline and transcript entries; malformed optional entries are excluded rather than causing the complete creative diagnosis to fail.
- Normalizes frame-observation text/list variations and preserves structured visual analysis in `video_analysis`.
- Preserves the current creative dimension requirement and existing conversion-intelligence behavior.
- Converts remaining Pydantic errors into a safe diagnostic containing field paths and error types only; model output and source ad content are not logged.
- Keeps the existing Gemini media upload, fallback models, and 503 retry behavior from the v1.6.1 media hotfix.

## Apply on Windows

1. Back up the two target files first (the commands below do this).
2. Extract this ZIP into the ADPULSE project root, preserving folders.
3. Rebuild and recreate only the API and worker containers.
4. Do not remove or recreate PostgreSQL, media, or n8n volumes.

```powershell
$Project = "C:\Users\athar\projects\ADPULSE-v1.5.0-N8N-SUBMISSION"
$Zip = "$HOME\Downloads\ADPULSE-v1.6.2-GEMINI-VALIDATION-HOTFIX.zip"
$Stamp = Get-Date -Format "yyyyMMdd-HHmmss"

Copy-Item "$Project\backend\app\services\analyzers.py" "$Project\backend\app\services\analyzers.py.$Stamp.bak"
Copy-Item "$Project\backend\app\api\routes\creative.py" "$Project\backend\app\api\routes\creative.py.$Stamp.bak"

Expand-Archive -LiteralPath $Zip -DestinationPath $Project -Force
Set-Location $Project

docker compose build api worker
docker compose up -d --no-deps api worker
docker compose ps api worker
```

## Retry only failed analyses

Do not run the Apify importer again. The five ad records and attached media already exist. In ADPULSE, open Creative X-Ray and select only an ad whose latest attempt is marked failed, then click **Run X-Ray** once. For queued/running jobs, use **Check status** instead.

## Validation

- New normalization tests: 2 passed.
- Backend suite: 88 passed, 1 skipped, 1 database-readiness test deselected because this isolated test environment has no live project database.
- Windows/Docker deployment and live Gemini execution still require verification on the user's machine.

No database migrations, frontend assets, environment files, API keys, or Docker volumes are changed by this patch.
