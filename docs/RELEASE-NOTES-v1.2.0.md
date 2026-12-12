# Release notes — ADPULSE v1.2.0

## Frame-level visual intelligence

- Adds backend FFmpeg frame sampling for video analysis, bounded to a maximum of eight representative frames.
- Samples timestamps across the full clip, creates small JPEG analysis inputs, and suppresses adjacent near-duplicate images using a lightweight perceptual comparison.
- Sends labelled frame references alongside the original video to Gemini for frame-specific observations.
- Persists frame observations and trusted extraction metadata inside the existing JSON analysis result; no new database table or destructive migration is required.
- Aligns every returned frame observation to server-owned frame IDs and exact extracted timestamps. Missing model observations are explicitly marked unavailable rather than fabricated.
- Adds frame-level fields for scene description, visible subjects, product visibility, setting, visual elements, on-screen text, brand visibility, composition, visual style, scene change, confidence and limitations.
- Adds a frame-aware storyboard inspector and evidence navigation to the corresponding source timestamp.
- Keeps the v1.1.2 browser-rendered timeline fallback for existing analyses that do not contain frame-level observations.
- Fixes the score gauge's flex-shrink/shape behavior with a fixed square footprint, top-origin conic progress arc and clamped 0–100 value.
- Preserves the roadmap: v1.3 Multimodal AI and evidence engine; v1.4 Creative comparison and DNA; v2.0 Integrated Creative Intelligence Lab.

## Data and compatibility

- No database schema migration is introduced; older saved analysis records remain valid because new fields have safe defaults.
- Uploaded video assets are never modified or deleted by frame extraction.
- Extracted JPEG bytes are temporary analysis inputs; saved observations and frame IDs are persisted in the existing analysis JSON.
- If FFmpeg frame extraction fails, the existing whole-video analysis can continue and the saved result carries an explicit limitation.

## Verification

- Backend baseline before v1.2 changes: 64 passed, 1 skipped.
- Backend after v1.2 changes: see `docs/TEST-REPORT-v1.2.0.md`.
- Live Gemini frame-observation quality, Docker rebuild and browser storyboard behavior require runtime verification with the user's API key and video media.
- Frontend production build status is reported separately; do not infer it from Python tests.

## Additional reliability correction

- Fixed the shared frontend API request helper to accept absolute health/readiness URLs while preserving the configured `/api/v1` base for ordinary API routes. This addresses the malformed `/api/v1http://...` request observed in the v1.1.2 local session.
