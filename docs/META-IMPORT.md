# Meta Ad Library link import — v1.1

ADPULSE accepts a specific Meta Ad Library URL and extracts its numeric library ID. The importer then attempts an optional **official Graph API node lookup** if `META_AD_LIBRARY_ACCESS_TOKEN` is configured. It does not scrape Meta pages, run a browser bot, follow arbitrary redirects, or download media from untrusted URLs.

## What link import can do

- Validate `facebook.com/ads/library/`, `facebook.com/ads/archive/`, and `facebook.com/ads/archive/render_ad/` links with exactly one numeric `id` parameter.
- Canonicalize the saved source URL to `https://www.facebook.com/ads/library/?id=<id>`.
- When the authorized API lookup succeeds, capture fields returned by Meta such as page name, primary creative text, link title/description, delivery start date, platforms, and the ad snapshot URL (with credential parameters removed).
- Preserve API metadata and provenance in an `AdObservation` record.
- Preserve manually entered values: later API enrichment only fills blank normalized fields.
- Save the source reference even when API access is not configured or the ad is outside available API coverage.

## Important Meta API coverage limitation

Meta's current Ad Library API documentation describes worldwide access for social-issue/election/political ads within the stated archive period and ads of any type delivered in the UK or EU within the stated period. It does not promise general API coverage for ordinary commercial ads delivered only in India. A valid token therefore does not guarantee that a particular public ad can be read.

A saved link is not proof that metadata or media were retrieved. The UI reports `metadata_status` as `imported`, `not_available`, or `not_configured`. Full visual/audio analysis still requires an original image or MP4 file uploaded by a user when no authorized media asset is available. An Ad Library snapshot URL is retained only as a source reference; ADPULSE does not treat it as a direct downloadable media URL.

## Optional configuration

1. Create/configure a Meta developer app and obtain an Ad Library API access token appropriate for the data and use case you are authorized to access.
2. Put the token only in the server-side `.env` file. Never add it to Vite variables or frontend source.

```dotenv
META_AD_LIBRARY_ACCESS_TOKEN=your_authorized_meta_ad_library_token
META_GRAPH_API_VERSION=v27.0
```

3. Rebuild/recreate the API service so the backend receives the new environment values:

```powershell
docker compose up -d --build api
```

The lookup uses a short timeout and a fixed `https://graph.facebook.com` host. If Meta returns an error, no matching object, or no useful metadata, import continues as a saved link and the user can complete capture manually. Provider errors and access tokens are not written to logs or database observations.

## Response contract

`POST /api/v1/imports/meta/url` returns:

- `import_status`: `link_saved` or `already_imported`.
- `metadata_status`: `imported`, `not_available`, or `not_configured`.
- `capture_status`: `manual_capture_required`.
- `message`: a user-facing next step that does not overstate access.

The route remains idempotent by Meta library ID and organization/workspace ownership. Cross-workspace conflicts return `409`. Invalid or non-Meta URLs return `422`.

## Compliance and data handling

Meta's Automated Data Collection Terms require express written permission for automated collection from Meta Company Products. The v1.1 importer therefore uses the official API integration only and does not scrape the public Ad Library webpage. Use only content you are authorized to process, and follow applicable Meta API and data-retention terms.
