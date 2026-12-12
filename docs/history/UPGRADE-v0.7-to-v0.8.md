# Upgrade from ADPULSE v0.7 to v0.8

The v0.8 source ZIP excludes `.env`, the local database, and uploaded media. Keep those local files separate and back them up before upgrading.

## Recommended Windows upgrade path

Open PowerShell and run from your projects folder:

```powershell
$Old = "C:\Users\athar\projects\ADPULSE-BUILD-02"
$New = "C:\Users\athar\projects\ADPULSE-BUILD-02-v0.8"
$Zip = "$env:USERPROFILE\Downloads\ADPULSE-v0.8.0.zip"

# Keep the existing v0.7 folder untouched.
New-Item -ItemType Directory -Force -Path $New | Out-Null
Expand-Archive -Path $Zip -DestinationPath $New -Force

# Copy only your private runtime files and persistent local data.
if (Test-Path (Join-Path $Old ".env")) {
    Copy-Item -LiteralPath (Join-Path $Old ".env") -Destination (Join-Path $New "ADPULSE-build-02\.env")
} else {
    Copy-Item (Join-Path $New "ADPULSE-build-02\.env.example") (Join-Path $New "ADPULSE-build-02\.env")
    Write-Host "Edit the new .env locally and add your Gemini key before starting the backend."
}
if (Test-Path (Join-Path $Old "data")) {
    New-Item -ItemType Directory -Force -Path (Join-Path $New "ADPULSE-build-02\data") | Out-Null
    Copy-Item (Join-Path $Old "data\*") (Join-Path $New "ADPULSE-build-02\data") -Recurse -Force
}
if (Test-Path (Join-Path $Old "media")) {
    New-Item -ItemType Directory -Force -Path (Join-Path $New "ADPULSE-build-02\media") | Out-Null
    Copy-Item (Join-Path $Old "media\*") (Join-Path $New "ADPULSE-build-02\media") -Recurse -Force
}

Set-Location (Join-Path $New "ADPULSE-build-02")
```

Change `$Zip` to the actual location of the downloaded release ZIP. Never share `.env` or paste the key into chat.

## Install and verify

```powershell
$PY = "C:\Users\athar\AppData\Local\Programs\Python\Python313\python.exe"
& $PY -m pip install -r requirements.txt
$env:PYTHONPATH = "backend"
& $PY -m pytest -q -rs backend/tests

Set-Location .\frontend
npm ci
npm run build
Set-Location ..
```

Start the backend and frontend using the commands in `README.md`.

## Database migration behaviour

On first v0.8 backend startup, existing v0.7 ads are assigned to a newly created `Default workspace`. Existing analysis history and media rows are intended to remain in place. The migration was smoke-tested against a v0.7-format SQLite database, but you must keep a separate backup and verify your local installation before removing v0.7.

Do not extract v0.8 over v0.7 until you have a backup. Keep the original folder until you have checked that ads, media and previous analyses appear correctly.
