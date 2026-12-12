# ADPULSE media import + Gemini transient retry hotfix

This hotfix addresses two concrete issues found in the uploaded ADPULSE v1.6.0 source and the user's worker logs:

1. The first direct-import PowerShell script only populated `media_url` metadata and explicitly left the ad as `copy_only`; it never downloaded or uploaded the creative file to `POST /api/v1/ads/{ad_id}/media`.
2. The Gemini fallback implementation switched models immediately after one 503 response. It did not retry with exponential backoff, although Google's guidance for transient 503/429 responses recommends backoff and retry.

## What this package changes

- `tools/ADPULSE-Direct-Apify-to-ADPULSE-Media.ps1` fetches fresh Laptime Apify records, reads the actor's documented `videoUrls`, `imageUrls`, `videoPreviewImageUrls`, `thumbnailUrl`, and carousel `cards` fields, downloads media immediately (Facebook CDN links expire), and uploads the file to ADPULSE's existing authenticated media endpoint.
- The script attaches a video where available; otherwise it tries an image or video preview. It does not claim video analysis when only a thumbnail was uploaded.
- It waits for an older in-progress analysis job to settle before queuing a fresh job, preventing an old copy-only job from racing the media upload.
- It uses the existing ADPULSE analysis-jobs endpoint and existing Creative X-Ray engine. It does not create a second analysis engine or a separate dashboard.
- `backend/app/services/analyzers.py` retries transient provider errors on the primary Gemini model with 2s/4s backoff, then tries fallbacks with a short pause between attempts.

## Apply on Windows PowerShell

1. Stop editing n8n for this acceptance test. Leave Docker and all volumes running.
2. Download and extract this ZIP to the project root, preserving folders:

```powershell
$Project = "C:\Users\athar\projects\ADPULSE-v1.5.0-N8N-SUBMISSION"
$Zip = "$HOME\Downloads\ADPULSE-v1.6.1-MEDIA-ANALYSIS-HOTFIX.zip"
Expand-Archive -LiteralPath $Zip -DestinationPath $Project -Force
```

3. Rebuild/recreate only the worker. Do not use `down -v` and do not recreate the database:

```powershell
Set-Location $Project
docker compose build worker
docker compose up -d --no-deps worker
docker compose ps worker
```

4. Run the media-aware import script:

```powershell
& "$Project\tools\ADPULSE-Direct-Apify-to-ADPULSE-Media.ps1"
```

It prompts securely for the Apify token, ADPULSE login and password. No secrets are written to the package or raw data file.

## Expected output fields

- Apify records fetched
- Ads imported
- Media assets uploaded (split into video and image)
- Copy-only fallbacks (only when media is not returned or cannot be downloaded/uploaded)
- Native ADPULSE analysis jobs queued

A video asset is passed into ADPULSE's existing video analyzer, including FFprobe validation, frame extraction and Gemini video processing. An image asset is passed into the existing image analyzer. A copy-only fallback is clearly reported if no supported media can be attached.

## Limitations

- Apify's Facebook CDN media URLs are temporary; this script downloads them immediately after scraping.
- The backend currently stores one latest asset per ad for analysis. For carousels, the script attaches the first usable media item; this does not yet represent full multi-card analysis.
- Videos over 100 MiB, over the app's configured maximum duration, or not supported MP4 will be rejected by the API. The script then attempts an image/preview fallback if available.
- Gemini 503 is an upstream provider availability response. Backoff improves resilience but cannot guarantee provider availability. If all retries and fallbacks return 503, the job still fails with an honest error; re-run only the failed analysis after provider availability returns.
- The PowerShell script supports Windows PowerShell 5.1+ and uses the installed .NET `System.Net.Http` assembly for multipart upload.
