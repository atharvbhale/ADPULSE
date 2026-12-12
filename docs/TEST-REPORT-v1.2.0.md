# ADPULSE v1.2.0 — verification report

## Baseline

The supplied v1.1.2 full-source archive was tested before modifications:

- Backend test suite: **64 passed, 1 skipped**.

## v1.2.0 verification performed

- Backend test suite: **68 passed, 1 skipped**.
- Python bytecode compilation: **passed** (`python -m compileall -q backend`).
- FFmpeg extraction test: **passed** using a generated 4-second test video; sampled frames were timestamped, readable JPEGs bounded to 640 px, and no more than eight frames were returned.
- Frame-reference normalization test: **passed**; server timestamps override model timestamps and unknown frame IDs are removed from evidence.
- TypeScript/TSX syntax transpilation: **9 source files, 0 syntax diagnostics** using the globally available TypeScript transpiler.
- CSS structural brace check: **passed**.
- Frontend API URL construction: inspected and corrected so absolute `/health` and `/ready` URLs are not prefixed with `/api/v1`.

## Not verified in this environment

- Full TypeScript project type-check and Vite production build. `npm ci --offline --ignore-scripts` could not install dependencies because the local npm cache did not contain `yallist@3.1.1` (`ENOTCACHED`). No production build is claimed.
- Docker image build or live container deployment.
- Live Gemini calls, provider model compatibility with the added image parts, and actual quality of frame-by-frame observations.
- Browser-side video seeking, cross-origin canvas capture and final gauge appearance at desktop/tablet/mobile sizes.

## Scope notes and limitations

- The extraction algorithm samples candidate timestamps at evenly spaced mid-intervals across the clip, then suppresses adjacent near-duplicate frames with a small grayscale perceptual comparison. It is not a semantic scene-cut detector.
- The model receives up to eight server-extracted still frames plus the original video. The saved result records trusted sample IDs/timestamps and model-generated observations. Missing frame descriptions are marked as unavailable rather than filled with invented content.
- Preview thumbnails are regenerated in the browser from the original media at the saved timestamps; extracted JPEG bytes are temporary model inputs and are not persisted as separate media assets.
- No database migration is required. New frame data is stored in the existing JSON `creative_analyses.result` field; old rows remain compatible through schema defaults.
- No external campaign metrics or performance outcomes are added or inferred.

## Release decision

This package is a **v1.2.0 implementation candidate** with the backend automated suite passing. Do not describe it as fully production-verified until a local frontend build, Docker rebuild, browser walkthrough and live Gemini video test are completed.
