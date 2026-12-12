# ADPULSE v1.6.0 — Feature and maturity matrix

A feature is labelled implemented when a code path and/or automated test exists. This does not mean hosted/production acceptance has passed.

| Area | Status | What is present | Remaining boundary |
|---|---|---|---|
| Authentication and sessions | Implemented; target acceptance pending | Opaque server sessions, CSRF, login throttling, password hash upgrade | Login throttle is process-local; no complete reset, email verification or invitation journey |
| Organisation/workspace isolation | Implemented in covered API paths | Organisation-scoped ad identity, workspace checks and workflow ownership | Needs target deployment penetration and cross-tenant acceptance |
| Durable analysis jobs | Implemented; runtime acceptance pending | Database-backed queue, leases/heartbeats and bounded retry lifecycle | Worker restart/recovery must be tested in target Compose |
| Creative X-Ray | Implemented; provider-dependent | Gemini analysis path, provenance, evidence checks, media metadata and history | Live Gemini call and media quality were not tested in this build |
| Evidence and quote verification | Implemented with limitations | Distinguishes captured copy, model transcript and model OCR; validates timestamps | Model transcript/OCR are not independent ground truth |
| Frame sampling/storyboard | Implemented best-effort | Bounded timestamped frames and video timeline jumps | Real-video coverage, FFmpeg and visual accuracy need target testing |
| Overview visualizations | Updated in v1.6.0 | Saved source mix, creative format, CTA labels, advertiser counts and database save-date activity | Counts are workspace records, not delivery or market metrics |
| Creative Library | Partial | Search/filter/select and saved X-Ray view | Pagination, tags and deletion remain limited |
| Evidence Inspector / Challenge | Implemented for review | Accept/edit/reject decisions and evidence-linked opportunities | Review is human triage, not independent factual verification |
| Creative Compare | Partial | Compare 2–4 saved analyses and evidence coverage | No spend, conversion or statistical comparison |
| Creative Genome | Partial | Descriptive counts of interpreted hook/emotion/audience labels | Free-text categories; not a validated taxonomy or audience research |
| White-Space Radar | Partial | Keyword overlap against user-supplied product facts | Not semantic retrieval or market-wide opportunity discovery |
| Experiment Forge | Core records implemented | Persist experiments, variants, result observations and learning notes | No automatic significance test or causal winner declaration |
| CSV result import | Implemented with bounds | Validates records before insertion | Metrics/attribution definitions remain user-supplied |
| n8n Apify/Gemini/PDF | Updated workflow; target runtime pending | Async Apify actor/run/dataset sequence, Laptime normalization, deterministic fallbacks and PDF reporting | Live Apify, Gemini credentials, Gotenberg and n8n execution must be tested on target |
| Report accuracy controls | Implemented in workflow | Source record IDs, interpretation mode, coverage and limitations in report | Model synthesis can still be wrong; verify each item against the source link |
| Demo workspace | Partial, illustrative | Fictional copy-only creatives and explicit sample labels | No licensed video/image demo set; local demo edits are browser-only |
| Campaign performance/attribution | Not implemented | — | No Meta/Google spend, reach, CTR, conversions or ROAS sync |
| Client share/report portal | Not implemented as a persisted app feature | n8n returns a PDF attachment | No authenticated share links or review portal |
| Retention/audit/deletion | Not pilot-complete | Limited resource deletion paths | Full audit log, media deletion workflow and retention controls remain |

## Interpretation contract

- `ad count` means returned/saved records, not an advertiser's full inventory.
- `days active` means the actor's source field, not proof of spend or effective delivery.
- Repeated title/body/format groups indicate repeated creative concepts, not repeated conversions or winning variants.
- Source-field coverage indicates metadata presence only, not creative quality.
- Hook, emotional angle, audience, persuasion and strategic-role labels are interpretations or hypotheses, not verified audience attributes.
- Model transcripts and OCR can support review but are not independent ground truth.
- An experiment result is a recorded observation; ADPULSE does not claim causality unless a suitable experimental design and analysis establish it.
