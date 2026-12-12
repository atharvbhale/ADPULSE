# ADPULSE v1.6.0 — Test and verification report

## Automated checks performed in this build environment

| Check | Result | Scope / limits |
|---|---:|---|
| Backend pytest | **87 passed, 1 skipped** | The skipped media test requires an MP4 fixture not included in the archive. |
| Python compile checks | **Passed** | `python -m compileall -q backend/app backend/tests migrations`. |
| Docker Compose YAML parse | **Passed** | Parsed service definitions: `db`, `api`, `worker`, `frontend`, `n8n`, `gotenberg`. Docker CLI/daemon was unavailable, so Compose interpolation and startup were not executed. |
| n8n workflow JSON and node graph | **Passed** | 22 nodes, 21 connection groups, no unresolved node references. |
| n8n Code-node JavaScript syntax | **Passed** | All 10 Code nodes compiled with Node's JavaScript parser. |
| n8n workflow smoke harness | **Passed** | In-memory source fixtures exercised request validation, Laptime mapping, duplicate-concept grouping, invalid evidence-ID removal, exact excerpt checks, deterministic fallback and HTML report generation. This is not a live n8n/Apify/Gemini run. |
| Frontend TypeScript/TSX syntax | **Passed** | 10 `.ts`/`.tsx` source files transpiled with zero syntax diagnostics. This is syntax-only, not a full type-check. |
| Full frontend type-check and Vite build | Not completed | `npm ci` could not complete in the build environment; run the documented install/build on the target machine. |
| Live Apify run and dataset response | Not run here | Requires the user's Apify Header Auth credential and actor access. The workflow now uses separate async run, bounded status polling and dataset retrieval requests. |
| Live Gemini synthesis | Not run | Requires the user's Gemini Header Auth credential, supported model access, quota and network. |
| Gotenberg PDF conversion | Not run | Requires target Compose network runtime. The report HTML generation path passed the local workflow smoke harness; binary PDF conversion remains unverified. |
| Browser end-to-end acceptance | Not run | Must be completed on the user's Windows Docker Desktop installation before customer or production deployment. |

## Backend suite

The supplied backend suite was executed from the extracted source tree:

```text
87 passed, 1 skipped
```

The skipped test requires a media fixture intentionally not present in the uploaded source archive.

## n8n workflow verification

The workflow is built for `laptime/facebook-ad-library-scraper` and follows the current Apify API pattern: start the actor, retrieve its run record, then retrieve dataset items using `defaultDatasetId`. It has bounded status polling (up to five status requests with a maximum 60-second wait per request), retry settings, response identity encoding, source-ID deduplication and explicit no-data behavior.

The local smoke harness used in-memory records solely to test mapping and evidence-safety logic. It does not represent real MySivi data, and those records are not bundled into the workflow or release.

AI evidence handling is guarded: model-supplied record IDs not present in the collected dataset are removed. An excerpt is marked `matched_to_captured_copy` only when its normalized text appears in the cited record's captured headline/ad copy; otherwise it is retained only with `model_excerpt_unverified`. This is not external fact verification, and paraphrases may be marked unverified even when semantically reasonable.

## Frontend build caveat

The ten frontend TypeScript/TSX files passed syntax transpilation. This does not prove type correctness or a deployable build. Dependency installation was unavailable in this environment. Run on the Windows target:

```powershell
Set-Location frontend
npm ci
npm run build
```

Resolve any actual compiler/build diagnostics before recording the Loom.

## Target-machine acceptance still required

1. Apply `docs/UPGRADE-v1.6.0.md` while preserving `.env`, PostgreSQL and media volumes.
2. Confirm `docker compose config --services`, container health and `http://localhost:8000/ready`.
3. Import the workflow and assign Apify and Gemini Header Auth credentials in n8n.
4. Test with limit 5 and search term `MySivi`; verify the Apify run status is `SUCCEEDED` and dataset records contain the expected Laptime fields.
5. Confirm normalized unique IDs, concept count and source-field mapping.
6. Confirm Gemini analysis mode or explicitly labelled deterministic fallback.
7. Inspect the generated PDF, its source URLs, excerpt-validation labels and caveats.
8. Exercise invalid Apify credentials, failed actor runs, actor timeouts, Gemini outage and Gotenberg errors.
9. Complete browser checks for upload, analysis job lifecycle, evidence review, experiments, CSV import, responsive layout and persisted state.

## Release status

v1.6.0 is a **submission release candidate**, not production-certified. Backend regression tests, Python compilation, workflow graph/code checks, workflow smoke harness, Compose YAML parsing and frontend syntax transpilation passed. Live providers, full frontend build, target Docker startup, PDF binary conversion, database backup/restore and browser acceptance remain required.
