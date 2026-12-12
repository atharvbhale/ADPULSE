# AI evaluation report — not yet benchmarked

## Status

**Status: Not evaluated.**

No live Gemini run or human-labelled ten-ad dataset was available during this implementation pass. Accordingly, this report contains no fabricated WER, CER, timestamp, evidence precision, classification, score-agreement, latency, failure-rate or cost results.

## Evaluation assets present

- `evaluation/template.json`: ten empty annotation slots.
- `evaluation/evaluate_adpulse.py`: evaluator for labelled reference/prediction pairs.
- `evaluation/README.md`: sampling composition, annotation method and metric interpretation.

An empty ten-row template is not ten evaluated advertisements. It is a data-entry scaffold.

## Measures supported by the harness

| Measure | Evidence required | Current measured value |
|---|---|---|
| Word error rate | Human reference and model transcript per ad | Not measured |
| OCR character error rate | Human-verified on-screen text and model output | Not measured |
| Timestamp MAE | Human reference start/end boundaries and predicted boundaries | Not measured |
| Evidence support rate / unsupported count | Independent reviewer labels for each evidence item | Not measured |
| Source-classification agreement | Human modality label and model modality label | Not measured |
| Creative-dimension MAE / within-one-point | Human 0–5 rating and model score | Not measured |
| Processing latency | Captured job processing time for each evaluation ad | Not measured |
| Failure rate | Total attempted calls and failed runs | Not measured |
| Cost per analysis | Real provider usage and applicable effective price schedule | Not measured |

## Pilot protocol

Use at least ten varied ads: English and Hindi/Hinglish speech, no-speech videos, static images, multi-scene video and offer-heavy creative. Preserve source media hashes. The reviewer must independently transcribe and annotate without copying model results. Label claims against what is present in the creative, not whether the advertiser's underlying claim is true.

Run with a fixed prompt and model ID; record model version and provenance fields. Keep raw model outputs and per-ad errors. Add a holdout set before making generalized accuracy claims.

## Execution

```powershell
Copy-Item evaluation/template.json evaluation/pilot-2026-12.json
# Fill the fields from real model runs and independent human annotation.
python evaluation/evaluate_adpulse.py evaluation/pilot-2026-12.json --output evaluation/pilot-report.json
```

A successful evaluation run is the generation of metrics from labelled records, not merely executing the script against the blank template.
