# ADPULSE v1.6.0 — Loom demonstration script

**Target length:** 5–7 minutes. Record only after the live steps below have passed in the target environment. Do not show credentials, private user data or API key screens.

## 0:00–0:35 — Product framing

“ADPULSE is an evidence-first creative intelligence workspace. It helps teams inspect what an ad says and shows, separate observations from interpretations, review evidence, and turn a reviewed opportunity into a measurable experiment. It is not an ad-attribution or ROAS-prediction product.”

Show the Overview dashboard. Explain that counts refer to saved records, not total market activity or impressions.

## 0:35–1:20 — Library and source context

Show Creative Library. Open a saved creative and identify the source record, captured copy, media type and any missing metadata. State clearly whether the current record is live source material or an illustrative demo item.

## 1:20–2:45 — Creative X-Ray and evidence

Run X-Ray on a permitted real creative only after the backend job completes. Show the summary, creative dimensions, source mix, evidence inspector, transcript/OCR labels and limitations. Open a frame/timeline jump only if the selected asset actually contains frame observations.

Say: “Model transcripts and OCR are model-derived observations, not independent verification. Audience and emotional-angle labels are hypotheses. The evidence list shows what source material supports each statement.”

## 2:45–3:35 — Comparison and patterns

Compare at least two saved creatives, then show Creative Genome. Explain that repeated analysis runs of the same source are not independent creative samples. Pattern counts are descriptions of returned analyses, not evidence that one pattern converts better.

## 3:35–4:35 — Human review and experiment learning

Accept, edit or reject a finding. Create an evidence-linked opportunity, convert it into an experiment, define the primary metric and guardrail, and enter an observed result or import a small validated CSV. Do not claim a statistically significant winner unless an appropriate analysis has actually been performed.

## 4:35–5:55 — n8n competitor research and PDF

Show the local n8n workflow canvas, then start the MySivi test webhook. Show the Apify run status, dataset retrieval and normalized records. Open the returned PDF. Point to the source-record count, creative-concept count, CTA/format distributions, linked Ad Library records, evidence gaps and mode label (Gemini synthesis or deterministic fallback).

If Apify or Gemini is unavailable, show the explicit fallback label and explain that the workflow does not fabricate records or present deterministic summaries as AI.

## 5:55–6:30 — Architecture and boundaries

Briefly show FastAPI, persisted analysis/workflow resources, worker, React frontend, n8n and Gotenberg. Close with the product principle: “ADPULSE explains what the source supports, what remains uncertain, and what a team should test next.”

## Pre-record checklist

- Docker services healthy; `/ready` returns ready.
- Browser console has no blocking error.
- A real source creative is available and permitted for the demo.
- Gemini live call is tested, or the deterministic fallback is intentionally demonstrated.
- Apify test request returns actual records, or the no-data fallback is accurately presented.
- Gotenberg returns a valid PDF.
- The PDF's source links open and all claims are traceable.
- The recording contains no API keys, passwords, private email, personal records or account identifiers.
