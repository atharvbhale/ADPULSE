# ADPULSE 10-ad evaluation pilot

This is an evaluation harness, not a pre-filled accuracy claim. The ten records in `template.json` are empty annotation slots. No predictions or human labels are fabricated.

## Pilot composition

Use ten varied creatives where possible:

1. Two English video ads with speech.
2. Two Hindi/Hinglish video ads.
3. Two videos without speech.
4. Two static image ads.
5. One complex multi-scene video.
6. One offer-heavy video or image.

Five ads can be used for an initial smoke pilot, but ten is preferred for the first baseline. Include different advertisers and industries; avoid ten near-identical ads from one campaign.

## Annotation process

For each ad:

1. Preserve the original media and record its file hash, source, media type, duration and dimensions outside any public report.
2. Run ADPULSE once with the chosen model/configuration. Save the unedited analysis output and record model name, run time, retries/fallbacks and end-to-end processing duration.
3. A human reviewer independently transcribes spoken audio and on-screen text from the original media. Do not copy the model's answer into the reference field.
4. Record reference and predicted timeline start/end values for comparable segments.
5. Review every model evidence item against the original image/video/audio. Mark `human_supported: true` only when the creative itself supports the observation. This is not external validation of an advertiser's claim.
6. Label modality independently (`audio`, `visual`, `captured_copy`, or an agreed controlled vocabulary) and record the model's predicted modality.
7. Have two reviewers independently score the creative dimensions on the same 0–5 rubric when possible; reconcile large disagreements before comparing with the model score.
8. Record wall-clock processing time from the job record/UI. Do not use a fabricated or estimated value.

## Metrics

- **WER:** word error rate for the transcript, calculated from manually verified reference and model prediction.
- **CER:** character error rate for on-screen text. Unicode characters are retained; whitespace is removed for the current pilot calculation.
- **Timestamp MAE:** mean absolute error across start and end boundaries, in seconds.
- **Evidence support rate:** share of reviewed evidence items supported by the supplied creative. It does not mean the advertiser's claim is true in the world.
- **Unsupported evidence count:** number of model evidence items a reviewer could not locate in the source media/captured copy.
- **Source classification accuracy:** agreement between reviewer modality labels and model modality labels.
- **Dimension MAE / within-one-point:** agreement with human 0–5 ratings. This is subjective rubric agreement, not objective performance prediction.
- **Mean processing seconds:** average measured end-to-end run time for records where the timing was captured.

## Template and report

1. Copy `template.json` to `pilot-2026-12.json`.
2. Fill reference/prediction pairs and labels. Keep missing values blank or omit the unlabelled record; do not enter `0` for missing labels.
3. Run:

```powershell
python evaluation/evaluate_adpulse.py evaluation/pilot-2026-12.json --output evaluation/pilot-report.json
```

The evaluator returns `null` for metrics with no labelled examples. A dataset with ten empty slots is **not** a ten-ad evaluation result. It is only a template.

## Interpretation limits

Ten ads are a small pilot and can expose obvious failure modes, not establish general accuracy across all advertisers, languages, industries, formats or model versions. Keep per-ad examples alongside aggregate metrics. Re-run the same fixed evaluation set when changing prompts, model versions or evidence rules, and add a separate holdout set before making broad quality claims.
