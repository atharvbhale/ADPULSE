# ADPULSE v1.2.0 — implementation audit

## Base inspected

- Full source: ADPULSE v1.1.2 source archive.
- User-provided patch: ADPULSE v1.1.2 reliability/storyboard overlay.
- The overlay's source files matched the corresponding files in the full-source archive; it was not sufficient by itself to rebuild the application.

## v1.1.2 findings relevant to v1.2

- Video metadata is obtained with FFprobe.
- Gemini receives the uploaded MP4 as a remote video part and returns a structured timeline and transcript.
- The prior storyboard captured up to eight browser-side thumbnails at model-returned timeline scene timestamps.
- Prior timeline entries were not separate persisted, frame-specific observations.
- The Creative X-Ray score uses a CSS conic-gradient ring; the previous layout allowed the ring to flex-shrink inside its score card.
- `CreativeAnalysis.result` is already a JSON column, allowing additive frame observations without a database schema migration.
- FFmpeg is installed in the backend Docker image, and Pillow is already a declared dependency.

## v1.2 implementation

- Added bounded server-side candidate sampling with FFmpeg and grayscale near-duplicate suppression.
- Added structured `FrameObservation` and extraction metadata to the analysis result schema.
- Extended the Gemini prompt to inspect labelled sample frames and associate direct visual evidence with frame IDs.
- Made server-generated IDs and timestamps authoritative; missing observations are explicitly represented and unknown frame evidence references are dropped.
- Preserved full-video analysis when frame extraction fails, with limitations recorded in the result.
- Added timestamp-linked selected-frame details and evidence-to-frame navigation in Creative X-Ray.
- Prevented the circular score ring from shrinking and made the gauge progress start at 12 o'clock.

## Boundaries

This release does not implement v1.3 multimodal evidence fusion, v1.4 cross-creative comparison/DNA improvements, or the v2.0 integrated lab. It also does not claim semantic object detection or OCR independent of Gemini's observations.

See `TEST-REPORT-v1.2.0.md` for the verification boundary.
