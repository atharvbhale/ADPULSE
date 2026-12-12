# ADPULSE media-aware competitor import (Windows PowerShell 5.1+)
# Fetches real Apify ad records, downloads available creative media immediately,
# uploads media to ADPULSE's authenticated media endpoint, then queues ADPULSE's
# existing native analysis jobs. Secrets are prompted and never written to disk.

$ErrorActionPreference = 'Stop'

function Convert-SecureStringToPlainText {
    param([Parameter(Mandatory = $true)][Security.SecureString]$SecureValue)
    $ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($SecureValue)
    try { return [Runtime.InteropServices.Marshal]::PtrToStringBSTR($ptr) }
    finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr) }
}

function Get-PropertyValue {
    param($Object, [string]$Name)
    if ($null -eq $Object) { return $null }
    $property = $Object.PSObject.Properties[$Name]
    if ($null -ne $property) { return $property.Value }
    return $null
}

function Get-TextValue {
    param($Object, [string[]]$Names)
    foreach ($name in $Names) {
        $value = Get-PropertyValue -Object $Object -Name $name
        if ($null -eq $value) { continue }
        if ($value -is [string] -or $value -is [ValueType]) {
            $text = [string]$value
        } else {
            $text = $null
            foreach ($nestedName in @('text','body','value','title')) {
                $nested = Get-PropertyValue -Object $value -Name $nestedName
                if ($nested -is [string] -and -not [string]::IsNullOrWhiteSpace($nested)) { $text = $nested; break }
            }
        }
        if (-not [string]::IsNullOrWhiteSpace($text)) { return $text.Trim() }
    }
    return $null
}

function Add-UrlValues {
    param([System.Collections.Generic.List[string]]$List, $Value)
    if ($null -eq $Value) { return }
    foreach ($entry in @($Value)) {
        if ($entry -is [string]) {
            if ($entry -match '^https://') { $List.Add($entry) }
            continue
        }
        foreach ($name in @('url','videoHdUrl','videoSdUrl','videoUrl','imageUrl','resizedImageUrl','videoPreviewImageUrl','src')) {
            $nested = Get-PropertyValue -Object $entry -Name $name
            if ($nested -is [string] -and $nested -match '^https://') { $List.Add($nested) }
        }
    }
}

function Get-MediaCandidates {
    param($Ad)
    $videos = New-Object 'System.Collections.Generic.List[string]'
    $images = New-Object 'System.Collections.Generic.List[string]'
    foreach ($field in @('videoUrls','videoUrl','videos')) { Add-UrlValues -List $videos -Value (Get-PropertyValue $Ad $field) }
    foreach ($field in @('imageUrls','imageUrl','thumbnailUrl','videoPreviewImageUrls','videoPreviewImageUrl','images')) { Add-UrlValues -List $images -Value (Get-PropertyValue $Ad $field) }
    $cards = Get-PropertyValue $Ad 'cards'
    foreach ($card in @($cards)) {
        foreach ($field in @('videoHdUrl','videoSdUrl','videoUrl')) { Add-UrlValues -List $videos -Value (Get-PropertyValue $card $field) }
        foreach ($field in @('imageUrl','resizedImageUrl','videoPreviewImageUrl')) { Add-UrlValues -List $images -Value (Get-PropertyValue $card $field) }
    }
    return [pscustomobject]@{
        Videos = @($videos | Select-Object -Unique)
        Images = @($images | Select-Object -Unique)
    }
}

function Get-MimeFromFile {
    param([string]$Path)
    $bytes = [System.IO.File]::ReadAllBytes($Path)
    if ($bytes.Length -lt 16) { throw 'Downloaded media file is too small to be valid.' }
    if ($bytes[0] -eq 0xFF -and $bytes[1] -eq 0xD8 -and $bytes[2] -eq 0xFF) { return 'image/jpeg' }
    if ($bytes.Length -ge 8 -and $bytes[0] -eq 0x89 -and $bytes[1] -eq 0x50 -and $bytes[2] -eq 0x4E -and $bytes[3] -eq 0x47 -and $bytes[4] -eq 0x0D -and $bytes[5] -eq 0x0A -and $bytes[6] -eq 0x1A -and $bytes[7] -eq 0x0A) { return 'image/png' }
    if ($bytes.Length -ge 12 -and [System.Text.Encoding]::ASCII.GetString($bytes,0,4) -eq 'RIFF' -and [System.Text.Encoding]::ASCII.GetString($bytes,8,4) -eq 'WEBP') { return 'image/webp' }
    if ($bytes.Length -ge 12 -and [System.Text.Encoding]::ASCII.GetString($bytes,4,4) -eq 'ftyp') { return 'video/mp4' }
    throw 'Downloaded file is not a supported JPEG, PNG, WebP or MP4 creative.'
}

function Download-MediaCandidate {
    param([string]$Url, [string]$TempDir)
    $tempPath = Join-Path $TempDir ([Guid]::NewGuid().ToString('N') + '.media')
    try {
        Invoke-WebRequest -Uri $Url -Method Get -OutFile $tempPath -UseBasicParsing -TimeoutSec 120 -Headers @{
            'User-Agent' = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/128 Safari/537.36'
            'Accept' = '*/*'
        } | Out-Null
        $length = (Get-Item -LiteralPath $tempPath).Length
        if ($length -gt 100MB) { throw 'Media exceeds the ADPULSE 100 MB upload limit.' }
        $mime = Get-MimeFromFile -Path $tempPath
        if ($mime -like 'image/*' -and $length -gt 12MB) { throw 'Image exceeds the ADPULSE 12 MB upload limit.' }
        if ($mime -eq 'video/mp4' -and $length -lt 12) { throw 'MP4 file is incomplete.' }
        $extension = switch ($mime) {
            'image/jpeg' { '.jpg' }
            'image/png'  { '.png' }
            'image/webp' { '.webp' }
            'video/mp4'  { '.mp4' }
        }
        $namedPath = [System.IO.Path]::ChangeExtension($tempPath, $extension)
        Move-Item -LiteralPath $tempPath -Destination $namedPath -Force
        return [pscustomobject]@{ Path = $namedPath; Mime = $mime; Bytes = $length }
    }
    catch {
        Remove-Item -LiteralPath $tempPath -Force -ErrorAction SilentlyContinue
        throw
    }
}

function Upload-MediaToAdpulse {
    param(
        [string]$ApiUrl,
        [int]$AdId,
        [string]$FilePath,
        [string]$MimeType,
        [string]$CsrfToken,
        [Microsoft.PowerShell.Commands.WebRequestSession]$WebSession
    )
    Add-Type -AssemblyName System.Net.Http
    $handler = [System.Net.Http.HttpClientHandler]::new()
    $handler.CookieContainer = $WebSession.Cookies
    $handler.UseCookies = $true
    $client = [System.Net.Http.HttpClient]::new($handler)
    $client.Timeout = [TimeSpan]::FromMinutes(3)
    $multipart = [System.Net.Http.MultipartFormDataContent]::new()
    $fileBytes = [System.IO.File]::ReadAllBytes($FilePath)
    $filePart = [System.Net.Http.ByteArrayContent]::new($fileBytes)
    $filePart.Headers.ContentType = [System.Net.Http.Headers.MediaTypeHeaderValue]::Parse($MimeType)
    $safeName = [System.IO.Path]::GetFileName($FilePath)
    $multipart.Add($filePart, 'file', $safeName)
    $request = [System.Net.Http.HttpRequestMessage]::new([System.Net.Http.HttpMethod]::Post, "$ApiUrl/api/v1/ads/$AdId/media")
    $request.Headers.Add('X-CSRF-Token', $CsrfToken)
    $request.Headers.Add('Accept', 'application/json')
    $request.Content = $multipart
    try {
        $response = $client.SendAsync($request).GetAwaiter().GetResult()
        $responseText = $response.Content.ReadAsStringAsync().GetAwaiter().GetResult()
        if (-not $response.IsSuccessStatusCode) {
            throw "ADPULSE media upload failed with HTTP $([int]$response.StatusCode): $responseText"
        }
        return ($responseText | ConvertFrom-Json)
    }
    finally {
        $request.Dispose(); $multipart.Dispose(); $client.Dispose(); $handler.Dispose()
    }
}

function Wait-ForExistingJobToSettle {
    param([string]$ApiBase, [int]$AdId, [Microsoft.PowerShell.Commands.WebRequestSession]$WebSession)
    $job = $null
    $job = Invoke-RestMethod -Uri "$ApiBase/api/v1/ads/$AdId/analysis-jobs/latest" -Method Get -WebSession $WebSession -TimeoutSec 20
    if ($null -eq $job -or $job.status -notin @('queued','running')) { return }
    Write-Host "  Existing analysis job $($job.status); waiting before attaching media..." -ForegroundColor Yellow
    $deadline = (Get-Date).AddMinutes(8)
    while ((Get-Date) -lt $deadline) {
        Start-Sleep -Seconds 5
        $job = Invoke-RestMethod -Uri "$ApiBase/api/v1/ads/$AdId/analysis-jobs/latest" -Method Get -WebSession $WebSession -TimeoutSec 20
        if ($null -eq $job -or $job.status -notin @('queued','running')) { return }
    }
    throw "Existing analysis for ADPULSE ad #$AdId did not settle within 8 minutes. Stop and inspect worker logs before creating a duplicate job."
}

$apiBase = 'http://localhost:8000'
$runTag = 'apify-laptime-media-' + (Get-Date -Format 'yyyyMMdd-HHmmss')
$downloads = Join-Path $HOME 'Downloads'
$rawPath = Join-Path $downloads 'ADPULSE-MySivi-Apify-Raw.json'
$tempDir = Join-Path $env:TEMP ('adpulse-media-' + [Guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $tempDir -Force | Out-Null

try {
    Write-Host "`n[1/5] Checking ADPULSE API..." -ForegroundColor Cyan
    $ready = Invoke-RestMethod -Uri "$apiBase/ready" -Method Get -TimeoutSec 10
    if ($ready.status -ne 'ready') { throw 'ADPULSE API is not ready.' }
    Write-Host 'ADPULSE API is ready.' -ForegroundColor Green

    Write-Host "`n[2/5] Fetching up to five active MySivi ads from Apify..." -ForegroundColor Cyan
    $apifySecure = Read-Host 'Paste your Apify API token (input hidden)' -AsSecureString
    $apifyToken = Convert-SecureStringToPlainText $apifySecure
    $actorInput = @{
        searchQueries = @('MySivi')
        country = 'IN'
        activeStatus = 'active'
        adType = 'all'
        mediaType = 'all'
        maxItems = 5
        fastMode = $true
        telemetry = $false
        outputFormat = 'laptime'
    }
    $actorUrl = 'https://api.apify.com/v2/actors/laptime~facebook-ad-library-scraper/run-sync-get-dataset-items?format=json&clean=true'
    try {
        $apifyResult = Invoke-RestMethod -Uri $actorUrl -Method Post -Headers @{ Authorization = "Bearer $apifyToken"; Accept = 'application/json' } -ContentType 'application/json' -Body ($actorInput | ConvertTo-Json -Depth 20) -TimeoutSec 300
    }
    finally { $apifyToken = $null; $apifySecure = $null }

    if ($apifyResult -is [System.Array]) { $ads = @($apifyResult) }
    elseif ($null -ne $apifyResult.items) { $ads = @($apifyResult.items) }
    elseif ($null -ne $apifyResult.data -and $apifyResult.data -is [System.Array]) { $ads = @($apifyResult.data) }
    else { $ads = @($apifyResult) }
    $apifyResult | ConvertTo-Json -Depth 40 | Set-Content -LiteralPath $rawPath -Encoding UTF8
    if ($ads.Count -eq 0) { throw "Apify returned zero records. Raw response: $rawPath" }
    Write-Host "Apify returned $($ads.Count) ad record(s)." -ForegroundColor Green

    Write-Host "`n[3/5] Signing in to ADPULSE..." -ForegroundColor Cyan
    $email = Read-Host 'ADPULSE account email'
    $passwordSecure = Read-Host 'ADPULSE account password (input hidden)' -AsSecureString
    $password = Convert-SecureStringToPlainText $passwordSecure
    $session = New-Object Microsoft.PowerShell.Commands.WebRequestSession
    try {
        $loginResponse = Invoke-WebRequest -Uri "$apiBase/api/v1/auth/login" -Method Post -ContentType 'application/json' -Body (@{ email = $email; password = $password } | ConvertTo-Json) -WebSession $session -TimeoutSec 30
    }
    finally { $password = $null; $passwordSecure = $null }
    $csrf = $loginResponse.Headers['X-CSRF-Token']
    if ([string]::IsNullOrWhiteSpace($csrf)) { throw 'ADPULSE login did not return the expected CSRF header.' }
    $workspaces = Invoke-RestMethod -Uri "$apiBase/api/v1/workspaces" -Method Get -WebSession $session -TimeoutSec 30
    $workspace = $workspaces | Where-Object { $_.is_default -eq $true } | Select-Object -First 1
    if ($null -eq $workspace) { $workspace = $workspaces | Select-Object -First 1 }
    if ($null -eq $workspace) { throw 'No active ADPULSE workspace found.' }
    Write-Host "Using workspace: $($workspace.name) (ID $($workspace.id))" -ForegroundColor Green

    Write-Host "`n[4/5] Importing ads and attaching source media..." -ForegroundColor Cyan
    $imported = 0; $mediaUploaded = 0; $videoUploaded = 0; $imageUploaded = 0; $queued = 0; $copyOnly = 0; $skipped = 0
    $failures = New-Object 'System.Collections.Generic.List[string]'
    $queuedJobs = New-Object 'System.Collections.Generic.List[object]'

    foreach ($ad in $ads) {
        $sourceId = Get-TextValue $ad @('adArchiveId','adArchiveID','ad_archive_id','id','adId')
        if ([string]::IsNullOrWhiteSpace($sourceId)) { $skipped++; continue }

        $copy = Get-TextValue $ad @('body','adText','primaryText','text','bodyText')
        $headline = Get-TextValue $ad @('title','headline','linkTitle')
        $description = Get-TextValue $ad @('linkDescription','description','caption')
        $cta = Get-TextValue $ad @('ctaText','callToAction','cta')
        $pageName = Get-TextValue $ad @('pageName','page_name','advertiserName')
        $pageUrl = Get-TextValue $ad @('pageUrl','page_url')
        $sourceUrl = Get-TextValue $ad @('url','adLibraryUrl','adUrl','ad_library_url')
        if ([string]::IsNullOrWhiteSpace($sourceUrl) -or $sourceUrl -notmatch '^https://') { $sourceUrl = "https://www.facebook.com/ads/library/?id=$sourceId" }
        $mediaCandidates = Get-MediaCandidates -Ad $ad
        $preferredUrl = $null
        if ($mediaCandidates.Videos.Count -gt 0) { $preferredUrl = $mediaCandidates.Videos[0] }
        elseif ($mediaCandidates.Images.Count -gt 0) { $preferredUrl = $mediaCandidates.Images[0] }
        $declaredType = if ($mediaCandidates.Videos.Count -gt 0) { 'video' } elseif ($mediaCandidates.Images.Count -gt 0) { 'image' } else { 'unknown' }

        $payload = @{
            workspace_id = [int]$workspace.id
            source = 'apify'
            source_ad_id = $sourceId
            source_url = $sourceUrl
            page_url = $pageUrl
            page_name = $pageName
            ad_text = $copy
            headline = if ($headline) { $headline.Substring(0, [Math]::Min(2000, $headline.Length)) } else { $null }
            description = if ($description) { $description.Substring(0, [Math]::Min(5000, $description.Length)) } else { $null }
            call_to_action = if ($cta) { $cta.Substring(0, [Math]::Min(150, $cta.Length)) } else { $null }
            media_type = $declaredType
            media_url = $preferredUrl
            collection_run_id = $runTag
            collected_at = [DateTime]::UtcNow.ToString('o')
            analysis_basis = if ($declaredType -eq 'video') { 'video' } elseif ($declaredType -eq 'image') { 'image' } else { 'copy_only' }
            raw_record = $ad
        }

        try {
            $ingested = Invoke-RestMethod -Uri "$apiBase/api/v1/ads" -Method Post -ContentType 'application/json' -Headers @{ 'X-CSRF-Token' = $csrf; Accept = 'application/json' } -WebSession $session -Body ($payload | ConvertTo-Json -Depth 40) -TimeoutSec 30
            $imported++
            $adId = [int]$ingested.ad.id
            $observationId = [int]$ingested.observation_id
            Write-Host "Imported $sourceId -> ADPULSE ad #$adId" -ForegroundColor Green

            # Let any prior copy-only job finish before attaching media and queuing a fresh media-aware analysis.
            Wait-ForExistingJobToSettle -ApiBase $apiBase -AdId $adId -WebSession $session

            $uploadedThisAd = $false
            $candidateList = New-Object 'System.Collections.Generic.List[object]'
            foreach ($url in @($mediaCandidates.Videos | Select-Object -First 2)) {
                $candidateList.Add([pscustomobject]@{ Url = $url; ExpectedKind = 'video' })
            }
            foreach ($url in @($mediaCandidates.Images | Select-Object -First 2)) {
                $candidateList.Add([pscustomobject]@{ Url = $url; ExpectedKind = 'image' })
            }
            foreach ($candidate in $candidateList) {
                $download = $null
                try {
                    $download = Download-MediaCandidate -Url $candidate.Url -TempDir $tempDir
                    $asset = Upload-MediaToAdpulse -ApiUrl $apiBase -AdId $adId -FilePath $download.Path -MimeType $download.Mime -CsrfToken $csrf -WebSession $session
                    $mediaUploaded++
                    if ($asset.media_kind -eq 'video') { $videoUploaded++ } else { $imageUploaded++ }
                    Write-Host "  Media attached: $($asset.media_kind), $($asset.byte_size) bytes, asset #$($asset.id)" -ForegroundColor Cyan
                    $uploadedThisAd = $true
                }
                catch {
                    $failures.Add("Ad $sourceId media candidate failed: $($_.Exception.Message)")
                }
                finally {
                    if ($download -and (Test-Path $download.Path)) { Remove-Item -LiteralPath $download.Path -Force -ErrorAction SilentlyContinue }
                }
                if ($uploadedThisAd) { break }
            }

            if (-not $uploadedThisAd) {
                $copyOnly++
                if ($mediaCandidates.Videos.Count -eq 0 -and $mediaCandidates.Images.Count -eq 0) {
                    $failures.Add("Ad ${sourceId}: Apify returned no imageUrls/videoUrls or card media URLs; copy-only import.")
                } else {
                    $failures.Add("Ad ${sourceId}: media URLs were present but could not be downloaded/uploaded; copy-only fallback.")
                }
            }

            if ($copy -or $headline -or $description -or $cta -or $uploadedThisAd) {
                try {
                    $jobBody = @{ observation_id = $observationId } | ConvertTo-Json
                    $job = Invoke-RestMethod -Uri "$apiBase/api/v1/ads/$adId/analysis-jobs" -Method Post -ContentType 'application/json' -Headers @{ 'X-CSRF-Token' = $csrf; Accept = 'application/json' } -WebSession $session -Body $jobBody -TimeoutSec 30
                    $queued++
                    $queuedJobs.Add([pscustomobject]@{ ad_id = $adId; source_id = $sourceId; job_id = $job.id; status = $job.status; media_uploaded = $uploadedThisAd })
                    Write-Host "  Native ADPULSE analysis job: $($job.status) (media=$uploadedThisAd)" -ForegroundColor Green
                }
                catch { $failures.Add("Ad $sourceId imported but analysis queueing failed: $($_.Exception.Message)") }
            }
        }
        catch { $failures.Add("Ad $sourceId import failed: $($_.Exception.Message)") }
    }

    $queuedJobs | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path $downloads 'ADPULSE-MySivi-Queued-Jobs.json') -Encoding UTF8
    Write-Host "`n========== ADPULSE MEDIA IMPORT SUMMARY ==========" -ForegroundColor Cyan
    Write-Host "Apify records fetched : $($ads.Count)"
    Write-Host "Ads imported          : $imported"
    Write-Host "Media assets uploaded : $mediaUploaded"
    Write-Host "  Video assets        : $videoUploaded"
    Write-Host "  Image assets        : $imageUploaded"
    Write-Host "Copy-only fallbacks   : $copyOnly"
    Write-Host "Analysis jobs queued  : $queued"
    Write-Host "Records skipped       : $skipped"
    Write-Host "Raw Apify JSON        : $rawPath"
    Write-Host "Queued job manifest   : $(Join-Path $downloads 'ADPULSE-MySivi-Queued-Jobs.json')"
    if ($failures.Count -gt 0) {
        Write-Host "`nItems needing attention:" -ForegroundColor Yellow
        $failures | ForEach-Object { Write-Host "- $_" -ForegroundColor Yellow }
    }
    Write-Host "`nOpen ADPULSE: http://localhost:3000 -> Creative Library / Creative X-Ray" -ForegroundColor Green
    Write-Host 'The worker will analyze attached media plus ad copy using the existing ADPULSE engine.' -ForegroundColor Green
}
finally {
    Remove-Item -LiteralPath $tempDir -Recurse -Force -ErrorAction SilentlyContinue
}
