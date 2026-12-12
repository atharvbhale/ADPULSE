# Security model and operator requirements

## Implemented in Stage 1

- User registration/login and account active flag.
- PBKDF2-HMAC-SHA256 password hashes with per-password random salt (310,000 rounds).
- Opaque random server-side sessions; only SHA-256 token hashes persisted; expiry and revocation fields.
- HttpOnly session cookie and CSRF token hash; cookie-authenticated unsafe methods require `X-CSRF-Token`.
- Membership-derived organisation context; server-side ownership checks across ads, workspaces, analyses, media metadata/files and job status.
- Owner/admin/strategist write guard; owner/admin workspace archive guard.
- Random media storage names; filename is not used as filesystem path.
- Media size/MIME/magic checks, image decode checks, dimensions cap, MP4 probe path.
- CORS explicit origin list. Production settings fail if secure cookies are disabled or localhost is included in `ALLOWED_ORIGINS`.
- API liveness `/health` and DB/migration readiness `/ready`.
- No Gemini API key is placed into a frontend environment variable.

## Still open before public customer use

1. Verify the isolated database-backed worker on PostgreSQL/Docker with crash/restart and concurrent-worker tests; add explicit cancellation and dead-letter inspection semantics.
2. Persistent private object storage and signed upload/download URLs; current local filesystem storage is not suitable for ephemeral containers or multi-instance service.
3. Rate limits and abuse controls for registration, login, media upload, synchronous and queued Gemini analysis.
4. Password reset, email verification, secure email delivery and membership invitations/admin role-management flow.
5. Security event/audit log and retention policy.
6. Antivirus/malware scanning; EXIF stripping; more constrained video probe/transcode process (ffprobe timeout/resource isolation must be verified under hostile inputs).
7. Request-size limits at reverse proxy/load balancer; production security headers including CSP/HSTS; TLS validation.
8. Dependency vulnerability audit for Python and a fresh npm audit/build when registries are reachable.
9. Backup restore test, deletion workflow, incident procedure and monitoring/alerting.
10. Prompt-injection test cases using adversarial copy, OCR and video speech.

## Production configuration

Set `ENVIRONMENT=production`, `SESSION_COOKIE_SECURE=true`, and `ALLOWED_ORIGINS` to exact public HTTPS origins. Use a secret manager for `GEMINI_API_KEY`, `POSTGRES_PASSWORD` and other credentials. Never print secrets in logs or support bundles.

## Reporting

Do not send secrets, customer media or full ad-copy payloads in bug reports. Include request ID, time window, route, non-sensitive status details and a redacted stack trace. See [operations runbook](OPERATIONS-RUNBOOK.md).

No SOC 2, ISO 27001, GDPR, DPDP Act, HIPAA or other legal/security compliance certification is claimed.
