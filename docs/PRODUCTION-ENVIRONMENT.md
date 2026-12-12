# Production environment configuration

## Required settings

| Variable | Purpose | Production guidance |
|---|---|---|
| `ENVIRONMENT` | Config validation mode | Set `production`. |
| `DATABASE_URL` | SQLAlchemy connection | Managed PostgreSQL; TLS/credentials via provider secret store. |
| `ALLOWED_ORIGINS` | CORS allowlist | Comma-separated exact HTTPS origins; no wildcards or localhost. |
| `SESSION_COOKIE_SECURE` | Secure session cookie | Must be `true`. |
| `SESSION_COOKIE_SAMESITE` | Cookie SameSite | Prefer `lax`; assess cross-site frontend/API deployment before choosing `none` (Secure is required). |
| `SESSION_TTL_HOURS` | Session lifetime | Review against customer policy; default 12 hours. |
| `GEMINI_API_KEY` | Provider secret | Backend secret only; never `VITE_` or frontend build args. |
| `GEMINI_MODEL` | Model ID | Default `gemini-3.8-flash`; validate lifecycle and account availability before deploy. |
| `MEDIA_DIR` | Local media storage path | Current adapter is local disk; mount a persistent volume until object storage is implemented. |
| `MAX_MEDIA_BYTES`, `MAX_VIDEO_BYTES` | Upload size limits | Align with reverse proxy and provider request-size limits. |
| `FFPROBE_PATH`, `FFMPEG_PATH` | Media binaries | Ensure pinned/managed system packages and resource limits. |

The actual names/defaults are defined in `backend/app/core/config.py`; update that file and its tests when adding settings.

## Production validation

`Settings` rejects `ENVIRONMENT=production` if `SESSION_COOKIE_SECURE` is false or if the configured CORS list includes localhost/127.0.0.1. This is a guardrail, not a complete production security review.

## Secrets

Use the hosting provider's encrypted secret store. Rotate secrets on suspected exposure. The sample `.env.example` contains placeholders only. Do not paste secrets into issue reports, commit history or frontend `.env` files.
