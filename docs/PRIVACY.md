# Privacy and data handling

## Data currently stored

- Account email and password hash.
- Organisation membership, role and session metadata (session/CSRF values are hashed in the database).
- Ad source references, advertiser/page fields and manually captured copy.
- Original uploaded image/video files on the configured local media directory.
- SHA-256 and descriptive metadata for uploaded media.
- AI analysis JSON, source/evidence fields, subjective scores and model provenance.

## External processing

When the user starts an analysis and Gemini is configured, ADPULSE sends captured ad text and optional uploaded image/video to Google Gemini. Gemini may receive advertiser content, voice, faces or other personal information depicted in the creative. Use only material you are authorised to process and review the provider's current terms, retention and data controls for your account before using customer information.

The Meta Ad Library importer only validates and stores a source URL reference. It does not scrape Meta or fetch arbitrary media.

## Current storage and access

Media is stored on local disk and served after organisation-scoped access checks. It is not private object storage, is not signed-url based and has no lifecycle retention/deletion automation. Hosted ephemeral disks can cause data loss. Back up the media directory and database together until an object storage adapter exists.

## User controls and missing functionality

- Logout revokes the current session.
- There is no self-service account deletion, organisation deletion, media retention scheduler, GDPR/DPDP request workflow, export of all account identity/session records, password reset or verified-email flow.
- Workspace JSON export exists in the frontend but does not include uploaded media bytes.
- Admin membership management/invitations are not implemented.

## Operator obligations

Publish a clear customer privacy notice, define retention/deletion periods, restrict production access, establish a lawful basis and review applicable Indian and other jurisdictional requirements before onboarding customers. This document is an engineering data-flow note, not legal advice or a compliance statement.
