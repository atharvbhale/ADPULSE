# ADPULSE v1.6.0 — n8n research workflow

This importable workflow runs the `laptime/facebook-ad-library-scraper` actor, retrieves its dataset separately, normalizes returned ad records, asks Gemini for evidence-linked qualitative synthesis, uses deterministic fallbacks when providers fail, computes source-field coverage, creates a visual HTML report and converts it to PDF through Gotenberg.

## Local services

- n8n editor: `http://localhost:5678` (local only)
- Test webhook: `http://localhost:5678/webhook-test/adpulse-creative-intelligence`
- Active webhook: `http://localhost:5678/webhook/adpulse-creative-intelligence`
- Gotenberg: internal Compose network, `http://gotenberg:3000`

Compose binds host-facing API, frontend and n8n ports to `127.0.0.1`. Do not expose the n8n editor or webhook directly to the public internet.

## Credentials after import

Credentials are deliberately not embedded in the workflow JSON. Configure these inside n8n after import:

1. Create or select an **Apify Header Auth** credential with header name `Authorization` and value `Bearer <your Apify API token>`. Assign it to **Start Apify Run**, **Wait for Actor Completion**, and **Get Apify Dataset Items**.
2. Create a **Gemini Header Auth** credential with header name `x-goog-api-key` and value `<your Gemini API key>`. Assign it to **Gemini Intelligence**.
3. The imported node URL uses `gemini-3.8-flash`. Confirm this model is enabled for your Google AI Studio key; change the node URL if you intentionally select another supported model. The key is not read from n8n environment variables, and workflow environment access remains blocked.

Do not put credential values into node parameters, workflow exports, screenshots or Loom recordings.

## Workflow behaviour

- `Start Apify Run` starts the Laptime actor with `waitForFinish=60`.
- `Wait for Actor Completion` queries the actor run with a bounded wait. If the actor is still `READY`/`RUNNING`, the workflow retries through a bounded loop (up to five status calls).
- `Get Apify Dataset Items` retrieves records from the run's `defaultDatasetId`; both Apify request nodes set `Accept-Encoding: identity`.
- `Normalize Ad Records` maps Laptime fields and deduplicates by `adArchiveId`. Creative concepts are grouped separately by normalized title, body and format.
- Gemini output must be valid JSON. The workflow requires actual collected record IDs for interpreted patterns, removes unknown IDs and checks whether quoted excerpts literally match captured ad copy. Non-matching excerpts are marked `model_excerpt_unverified`; no match is presented as external factual verification.
- If collection fails or returns no records, the workflow creates a no-data PDF. It does not inject cached or fictional competitor ads.
- If Gemini fails or returns invalid JSON, the workflow labels the result `deterministic_fallback`; its summary is based only on the source fields actually returned. Apify and Gemini HTTP nodes have bounded retry settings and continue to the appropriate no-data/deterministic fallback path on errors.
- The PDF includes record counts, concept counts, advertiser counts, source-field coverage, format/CTA distributions, pattern interpretation, caveats and links to the source Ad Library records.

## Webhook request

Example request for the first MySivi India test:

```json
{
  "sourceLabel": "MySivi India competitor research",
  "limit": 5,
  "actorInput": {
    "searchQueries": ["MySivi"],
    "country": "IN",
    "activeStatus": "active",
    "adType": "all",
    "mediaType": "all",
    "sortBy": "relevance"
  }
}
```

The workflow clamps `limit` to 1–100 and fixes actor output format to `laptime`. Search query defaults to `MySivi` if no `actorInput.searchQueries` is supplied.

## Test and activate

1. Start local services after the root `.env` has `POSTGRES_PASSWORD` and `N8N_ENCRYPTION_KEY` configured.
2. Open n8n and sign in using its local owner account.
3. Import `workflows/adpulse-apify-gemini-report.json`.
4. Assign the Header Auth credentials described above.
5. Test with `limit: 5` using the test webhook.
6. Inspect the full execution, verify the actor state is `SUCCEEDED`, confirm normalized records and source IDs, and open the PDF.
7. Test a deliberately unavailable provider credential and confirm the fallback labels are honest.
8. Activate only after these checks pass.

See `docs/UPGRADE-v1.6.0.md` for a PowerShell test request and `docs/LOOM-SCRIPT-v1.6.0.md` for a recording walkthrough.

## Scoring and evidence limits

The source-field coverage percentage reports the proportion of eight metadata fields present across returned records. It is not a score of creative quality, persuasion, or campaign performance. Ad counts and active-days metadata do not establish impressions, reach, spend, conversions or effectiveness. Gemini statements are interpretations over source records, not independently verified facts.

The workflow does not write results into ADPULSE's PostgreSQL workflow tables; this n8n path delivers a PDF. The core ADPULSE application has its own authenticated analysis, review, opportunity and experiment workflow.

## Operational limits

Actor schemas and output fields can change. This workflow is tied to the Laptime schema and needs a live check against the actor version and account permissions. The bounded polling may return a no-data report if the actor has not finished within its retry budget. Provider quota, model availability, credential assignment, n8n runtime, Gotenberg, PDF conversion and target Docker health must be tested on the user's machine.
