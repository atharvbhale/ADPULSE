# ADPULSE v1.3.0 — Trust and reliability

This is the first cumulative milestone in the v1.5.0 source package.

## Included

- Context-sensitive offer/trial validation. One-time offers no longer inherit subscription-only requirements.
- Source-context-aware verification for ad copy, model transcript and model OCR.
- Explicit unverified statuses for model-derived transcript/OCR matches.
- Asset-duration and interval validation for evidence timestamps.
- Denser opening-hook frame sampling with bounded total sampling.
- Alembic-head-aware `/ready` status.
- Demo entry no longer calls logout for an existing real user.
- Stable CSRF derivation across multiple tabs in the same session.
- Login throttling and PBKDF2 rehash upgrade after successful authentication.
- Organisation-scoped external ad identity for independent saves of a public ad by different organisations.
- Cumulative provider token usage across calls/retries when returned by the provider.

## Verification

The cumulative backend suite is recorded in `docs/TEST-REPORT-v1.5.0.md`. Historical milestone-specific test snapshots are not maintained as separate release archives.
