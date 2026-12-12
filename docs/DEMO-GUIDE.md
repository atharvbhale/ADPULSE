# Five-minute interview demo — safe local path

## Before the interview

1. Run the API and frontend locally; use a private test account and disposable local database.
2. Configure a Gemini key server-side if demonstrating a live X-Ray. Never screen-share the `.env` file.
3. Prepare one ad you have permission to use, with its original media and captured copy. Avoid confidential customer material.
4. Verify `/ready`, the worker process, login and the exact model name you will show. If live Gemini is unavailable, demonstrate the existing app using previously saved analyses only if you can verify their origin; clearly say they are historical test data.

## Five-minute flow

**0:00–0:40 — Problem and positioning**

“Creative teams can collect ads and generate summaries, but the hard part is understanding what the creative actually communicates, which observations are supported by the source and what to test next. ADPULSE is an evidence-first creative intelligence workspace.”

**0:40–1:20 — Tenant and data boundary**

Show account login and an organisation workspace. Explain that the browser's workspace selector is a preference while authorisation is derived server-side from the signed-in membership. Mention cross-organisation tests.

**1:20–2:30 — Import and Creative X-Ray**

Show a validated Ad Library reference or manually captured ad, attach an authorised image/video, and run X-Ray. Point out that the progress bar is indeterminate, not a fake completion percentage. Identify the model used.

**2:30–3:45 — Evidence inspector**

Explain an exact captured-copy quote vs a model visual observation vs a generated transcript. Show that advertiser claims are not treated as externally verified facts. Mention limitations and source provenance.

**3:45–4:30 — Engineering deep dive**

Describe structured JSON/Pydantic validation, source verification, prompt/model metadata, token counts when returned, fallback/retry record, Alembic migration and partial unique active-job index. Show that the API persists a job payload and a separate worker claims it with an expiring lease; mention the analysis/job idempotency link and the SQLite recovery tests.

**4:30–5:00 — Honest limitations and next stage**

State plainly: the database-backed queue and worker recovery are implemented and covered by SQLite tests, but Postgres/Docker process-restart validation remains outstanding; media is local-disk; live AI evaluation and full production deployment are not verified. The next engineering step is private object storage, rate limiting and ten-ad human evaluation.

## Avoid these claims

Do not say “production-ready”, “enterprise secure”, “market validated”, “highly available”, “100% accurate”, or that the model proves advertiser claims. Describe the queue accurately as a PostgreSQL-backed single-table worker queue, not as a Redis broker or a proven high-availability distributed system.
