#!/usr/bin/env python3
"""Evaluate ADPULSE predictions against manually annotated creative evidence.

This script intentionally computes only metrics whose human labels are present.
It does not claim that advertiser claims are externally true or predict campaign outcomes.
"""
from __future__ import annotations

import argparse
import json
import re
import unicodedata
from pathlib import Path
from statistics import mean
from typing import Any


def normalize(value: str) -> str:
    value = unicodedata.normalize("NFKC", value).casefold()
    return " ".join(re.findall(r"[\w₹]+", value, flags=re.UNICODE))


def edit_distance(left: list[str], right: list[str]) -> int:
    previous = list(range(len(right) + 1))
    for i, token in enumerate(left, 1):
        current = [i]
        for j, other in enumerate(right, 1):
            current.append(min(
                current[-1] + 1,
                previous[j] + 1,
                previous[j - 1] + (token != other),
            ))
        previous = current
    return previous[-1]


def error_rate(reference: str, prediction: str, unit: str) -> float | None:
    ref = normalize(reference) if unit == "word" else unicodedata.normalize("NFKC", reference).casefold().replace(" ", "")
    hyp = normalize(prediction) if unit == "word" else unicodedata.normalize("NFKC", prediction).casefold().replace(" ", "")
    ref_units = list(ref.split()) if unit == "word" else list(ref)
    hyp_units = list(hyp.split()) if unit == "word" else list(hyp)
    if not ref_units:
        return None
    return edit_distance(ref_units, hyp_units) / len(ref_units)


def nonempty_pair(value: Any) -> tuple[str, str] | None:
    if not isinstance(value, dict):
        return None
    reference = value.get("reference")
    prediction = value.get("prediction")
    if not isinstance(reference, str) or not isinstance(prediction, str) or not reference.strip():
        return None
    return reference, prediction


def evaluate(data: dict[str, Any]) -> dict[str, Any]:
    ads = data.get("ads", [])
    if not isinstance(ads, list):
        raise ValueError("Input JSON must contain an 'ads' array.")

    transcript_wers: list[float] = []
    onscreen_cers: list[float] = []
    timestamp_errors: list[float] = []
    supported = unsupported = 0
    modality_correct = modality_total = 0
    dimension_errors: list[float] = []
    dimension_within_one = 0
    processing_times: list[float] = []
    per_ad: list[dict[str, Any]] = []

    for ad in ads:
        ad_id = str(ad.get("ad_id", "UNLABELLED"))
        transcript = nonempty_pair(ad.get("transcript"))
        on_screen = nonempty_pair(ad.get("on_screen_text"))
        ad_wer = error_rate(*transcript, "word") if transcript else None
        ad_cer = error_rate(*on_screen, "char") if on_screen else None
        if ad_wer is not None:
            transcript_wers.append(ad_wer)
        if ad_cer is not None:
            onscreen_cers.append(ad_cer)

        for item in ad.get("timestamps", []):
            try:
                start_error = abs(float(item["reference_start"]) - float(item["prediction_start"]))
                end_error = abs(float(item["reference_end"]) - float(item["prediction_end"]))
            except (KeyError, TypeError, ValueError):
                continue
            timestamp_errors.extend([start_error, end_error])

        ad_supported = ad_unsupported = 0
        for item in ad.get("evidence", []):
            if isinstance(item, dict) and isinstance(item.get("human_supported"), bool):
                if item["human_supported"]:
                    supported += 1
                    ad_supported += 1
                else:
                    unsupported += 1
                    ad_unsupported += 1

        ad_mod_correct = ad_mod_total = 0
        for item in ad.get("source_classifications", []):
            if not isinstance(item, dict):
                continue
            expected = item.get("human_label")
            predicted = item.get("model_label")
            if isinstance(expected, str) and isinstance(predicted, str) and expected.strip() and predicted.strip():
                modality_total += 1
                ad_mod_total += 1
                if normalize(expected) == normalize(predicted):
                    modality_correct += 1
                    ad_mod_correct += 1

        ad_dimension_errors: list[float] = []
        for scores in ad.get("dimension_scores", {}).values():
            if not isinstance(scores, dict):
                continue
            try:
                human = float(scores["human"])
                model = float(scores["model"])
            except (KeyError, TypeError, ValueError):
                continue
            if not (0 <= human <= 5 and 0 <= model <= 5):
                continue
            error = abs(human - model)
            dimension_errors.append(error)
            ad_dimension_errors.append(error)
            if error <= 1:
                dimension_within_one += 1

        latency = ad.get("processing_seconds")
        if isinstance(latency, (int, float)) and latency >= 0:
            processing_times.append(float(latency))

        per_ad.append({
            "ad_id": ad_id,
            "creative_type": ad.get("creative_type"),
            "transcript_wer": ad_wer,
            "on_screen_text_cer": ad_cer,
            "evidence_supported": ad_supported,
            "evidence_unsupported": ad_unsupported,
            "source_classification_accuracy": (ad_mod_correct / ad_mod_total) if ad_mod_total else None,
            "dimension_mae": mean(ad_dimension_errors) if ad_dimension_errors else None,
            "processing_seconds": latency if isinstance(latency, (int, float)) else None,
        })

    return {
        "dataset_name": data.get("dataset_name", "ADPULSE evaluation"),
        "ads_in_file": len(ads),
        "ads_with_transcript_labels": len(transcript_wers),
        "ads_with_on_screen_text_labels": len(onscreen_cers),
        "metrics": {
            "transcript_word_error_rate": mean(transcript_wers) if transcript_wers else None,
            "on_screen_text_character_error_rate": mean(onscreen_cers) if onscreen_cers else None,
            "timestamp_mean_absolute_error_seconds": mean(timestamp_errors) if timestamp_errors else None,
            "evidence_support_rate": supported / (supported + unsupported) if supported + unsupported else None,
            "evidence_supported_count": supported,
            "evidence_unsupported_count": unsupported,
            "source_classification_accuracy": modality_correct / modality_total if modality_total else None,
            "source_classification_examples": modality_total,
            "dimension_mean_absolute_error": mean(dimension_errors) if dimension_errors else None,
            "dimension_scores_within_one_point": dimension_within_one,
            "dimension_score_examples": len(dimension_errors),
            "mean_processing_seconds": mean(processing_times) if processing_times else None,
        },
        "per_ad": per_ad,
        "interpretation": [
            "WER and CER are computed only where manual reference text is supplied.",
            "Evidence support means supported by the supplied creative, not externally verified as true.",
            "Dimension agreement is a human-rating comparison, not objective model accuracy.",
            "A 5–10 ad pilot is a useful initial baseline, not proof of industry-wide accuracy.",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", nargs="?", default="evaluation/template.json", help="Annotated evaluation JSON")
    parser.add_argument("--output", help="Optional path for the JSON report")
    args = parser.parse_args()

    input_path = Path(args.input)
    try:
        data = json.loads(input_path.read_text(encoding="utf-8"))
        report = evaluate(data)
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        parser.error(str(exc))

    output = json.dumps(report, ensure_ascii=False, indent=2)
    if args.output:
        Path(args.output).write_text(output + "\n", encoding="utf-8")
        print(f"Report written to {args.output}")
    print(output)
    if report["metrics"]["evidence_unsupported_count"]:
        print("\nREVIEW REQUIRED: unsupported evidence claims were annotated.")
    if report["ads_in_file"] < 5:
        print("\nPILOT NOTE: use at least 5 varied ads for the initial evaluation.")
    elif report["ads_in_file"] < 10:
        print("\nPILOT NOTE: 10 varied ads are preferred for the planned initial baseline.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
