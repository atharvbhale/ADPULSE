# ADPULSE v1.5.0 — Feature implementation matrix

This matrix describes the included source package. “Implemented” means there is a code path and/or automated test for the described behaviour; it does not imply that target-host Docker/browser acceptance has been completed.

| Area | Status | What is present | Remaining boundary |
|---|---|---|---|
| Authentication and sessions | Implemented, acceptance pending | Opaque server sessions, CSRF, login throttling, password-hash rehash on successful login | Login throttle is process-local; no full password reset, email verification or invitations |
| Organisation isolation | Implemented in covered API paths | Organisation-scoped ad identity, workspace checks and workflow ownership checks | Must run target-environment penetration/acceptance tests before client data |
| Durable analysis jobs | Existing implementation retained | Database-backed queue, leases/heartbeats and bounded retry lifecycle | Worker failure/recovery needs Docker acceptance test in target environment |
| Creative X-Ray | Implemented, provider-dependent | Gemini analysis path, prompt provenance, evidence checks, media metadata and analysis history | Live Gemini call not run for this package; model transcript/OCR is not independent truth |
| Offer and trial verification | Implemented | Trial-only and recurring-only checks require contextual offer evidence | Product fact quality remains dependent on user-supplied facts and model extraction |
| Quote/timestamp verification | Implemented with limitations | Ad-copy matching; model transcript/OCR source-match states; asset-duration interval validation | Model OCR/transcript can be wrong; independent human/source verification remains necessary |
| Frame sampling | Implemented, best-effort | Denser opening-hook samples with bounded sampling | No persisted first-class frame table; FFmpeg availability and visual quality need real media testing |
| Historical media versions | Implemented in API | Analysis-specific media/meta endpoints, tenant-scoped | Needs browser acceptance against real multi-version media in target Compose |
| Overview | Partial | Counts and summaries over currently loaded workspace records | Not a full analytics/attribution dashboard; some aggregates are client-calculated |
| Creative Library | Partial | Listing/search/filter and select-to-X-Ray path | Existing API list limit/pagination and tagging/deletion need further work |
| Evidence Inspector / Challenge | Implemented for human review | Accept/edit/reject actions; review snapshots persisted in live mode; evidence-linked opportunity creation | Does not assert external factual truth; demo review edits remain browser-local |
| Product facts | Implemented | Create/list/delete facts scoped by organisation, workspace and brand name | Brand is a scoped name field, not a full first-class brand entity with role/ownership metadata |
| Creative Compare | Partial | Compare 2–4 saved analyses across extracted dimensions and evidence coverage | No spend/performance/statistical comparison; requires saved analyses |
| Creative Genome | Partial | Summaries/tallies from returned analysis labels | Exact/free-text categories; not a versioned taxonomy or robust multi-client taxonomy engine |
| White-Space Radar | Partial | Compares selected workspace creatives against user-supplied brand facts via keyword overlap | Not semantic retrieval, market-wide competitor discovery or a validated opportunity score |
| Experiment Forge | Implemented for core records | Persist experiment, status, variants, manual result observations and learning; can link a reviewed opportunity | No statistical significance/winner determination; user must define metric/guardrail and context |
| Results CSV import | Implemented | Live UI upload and backend bounded/validated import | Customer CSV mapping/metric schemas vary; imported values remain observations, not attribution truth |
| Demo workspace | Partial, intentionally illustrative | Multi-creative fictional copy-only fixtures; browser-local review/experiment actions; no API logout | No licensed image/video demo media, server-side per-visitor seed or isolated server demo tenant; demo doesn't run Gemini |
| Meta Ad Library import | Partial | Validated reference registration and optional official Graph API lookup | Does not scrape or download arbitrary competitor commercial ad media |
| Client report/share | Not implemented | — | PDF/share links and client review portal remain future work |
| Deletion/retention/audit | Not pilot-complete | Product fact deletion exists | Full ad/media deletion, retention automation, comprehensive audit and restore policy still needed |
| Campaign platform sync | Not implemented | — | No Meta/Google spend, conversion or account sync |
| AI evaluation | Starter harness | Existing evaluation runner/template retained; regression tests expanded | Human-labelled golden dataset and published measured accuracy gates remain unfinished |

## Recommended product demonstration path

1. Open the fictional demo workspace and explain that all sample brands/creatives/results are illustrative.
2. Open a sample creative and inspect the copy-only X-Ray output; do not imply that the sample has original video evidence.
3. In an authenticated live workspace, add a brand-specific fact and attach a permitted creative.
4. Run X-Ray, open the evidence review queue and accept/edit/reject a finding.
5. Create an evidence-linked opportunity; create an experiment and link it to that opportunity.
6. Add control/variant records, manually enter a result or import a CSV, then save a learning.
7. Explain that results are recorded observations; ADPULSE does not declare a winner or predict ROAS.

For submission, demonstrate the UI and API/test evidence separately from claims that require live external services.
