# AI pipeline and evidence integrity

## Current flow

1. Resolve the selected ad, observation and latest media asset.
2. Build the supplied copy source from captured primary text, headline, description and CTA.
3. Compute an input SHA-256 from captured text plus the media asset hash.
4. Probe MP4 metadata where applicable; validate timeline/transcript boundaries against source duration.
5. Send prompt + source text + optional image/video to Google Gemini using JSON response mode.
6. On transient provider capacity/server errors only, attempt configured fallback model IDs.
7. Parse model JSON and normalize controlled variations. Required creative dimensions must have valid 0–5 integer scores, non-empty rationale and evidence arrays.
8. On selected schema/format failures, issue one output-correction retry; it is not a retry loop.
9. Validate with Pydantic `CreativeAnalysisResult`, verify copy evidence, retain model observation/transcription provenance and compute the existing subjective creative score.
10. Persist analysis result with prompt/model/token/retry/fallback/time metadata.
11. Delete a temporary Gemini video upload when processing exits; remote deletion failure is logged by exception type only.

## Evidence vocabulary

Evidence should distinguish source type and status:

- Captured ad copy: exact copy quote can be checked against stored captured text.
- Visual/model observation: what the model reports seeing in image/video frames; not independent human verification.
- Audio/model transcription: generated speech transcript and associated claims; unverified until a human checks the original audio.
- Advertiser claim: a statement made in the ad; its appearance in the source does not prove that the statement is true.
- Model hypothesis: strategic interpretation or audience/objection hypothesis, not a measured customer fact.
- Human-verified conclusion: only use when an actual human review has been recorded; current UI supports visible evidence/status context but does not implement a full audit/reviewer workflow.

The former MySivi-specific hardcoded evidence enrichment has been removed from the analysis path and its module deleted. The remaining verifier is brand-agnostic and can classify/verify evidence only against supplied content; it must not inject claims based on page name or advertiser identity.

## Prompt and model provenance

- `PROMPT_VERSION`: `adpulse-xray-1.0.0`.
- `model_name`: model ID actually selected by the adapter for the successful response.
- `model_version`: copied from provider response metadata when present.
- `input_tokens`, `output_tokens`, `total_tokens`: copied from `usage_metadata` where available; absent values remain null.
- `retry_count`: additional provider attempts plus the single schema-correction attempt.
- `fallback_model`: actual fallback model ID when used.
- `processing_ms`: measured time spent in analyzer construction, provider upload/request/response and parsing; it is not the full user-visible job duration.
- `estimated_cost_usd`: currently null. A correct cost model must account for model, input/output tokens, image/video/audio usage, caching, priority tier and effective dated pricing. No made-up estimate is persisted.

## Current model default

The checked-in default is `gemini-3.8-flash`. Google's model lifecycle page lists it as released on September 2, 2026 with no shutdown date announced when checked on December 10, 2026; the same page lists `gemini-2.5-flash` as shut down on December 1, 2026 and its API path as routing to `gemini-3.5-flash-lite`. Re-check lifecycle before every release: <https://ai.google.dev/gemini-api/docs/deprecations>.

## Reliability and limits

- Live Gemini calls were not run in this environment because no API key was provided.
- The response metadata extraction is unit-tested with synthetic response objects; this is a parser test, not a provider integration test.
- Provider fallback availability/media support is unverified. The configured candidate list must be rechecked against the current Gemini API model list before release.
- Analysis cost is not yet priced or metered. Unlimited hosted analysis must not be enabled until usage and cost controls are implemented.
- No ten-ad human-labelled evaluation has been completed. See [AI evaluation report](AI-EVALUATION-REPORT.md).
- Uploaded ad copy/media are untrusted. Prompt language asks the model to treat embedded content as source data rather than instructions, but the complete prompt-injection threat model has not yet been penetration-tested.
