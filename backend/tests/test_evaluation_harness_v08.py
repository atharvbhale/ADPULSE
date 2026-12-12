import importlib.util
from pathlib import Path


SCRIPT = Path(__file__).resolve().parents[2] / "evaluation" / "evaluate_adpulse.py"
SPEC = importlib.util.spec_from_file_location("adpulse_evaluator", SCRIPT)
EVALUATOR = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(EVALUATOR)


def test_evaluation_harness_returns_null_for_unlabelled_metrics():
    report = EVALUATOR.evaluate({"dataset_name": "empty pilot", "ads": [{"ad_id": "A1"}]})
    assert report["ads_in_file"] == 1
    assert report["metrics"]["transcript_word_error_rate"] is None
    assert report["metrics"]["evidence_support_rate"] is None
    assert report["metrics"]["mean_processing_seconds"] is None


def test_evaluation_harness_calculates_transcript_and_evidence_metrics():
    data = {
        "dataset_name": "known test",
        "ads": [{
            "ad_id": "A1",
            "transcript": {"reference": "hello world", "prediction": "hello there"},
            "on_screen_text": {"reference": "Save 20%", "prediction": "Save 20%"},
            "timestamps": [{
                "reference_start": 1.0,
                "prediction_start": 1.5,
                "reference_end": 2.0,
                "prediction_end": 2.5,
            }],
            "evidence": [
                {"human_supported": True},
                {"human_supported": False},
            ],
            "source_classifications": [{"human_label": "audio", "model_label": "audio"}],
            "dimension_scores": {"hook": {"human": 4, "model": 3}},
            "processing_seconds": 12.0,
        }],
    }
    metrics = EVALUATOR.evaluate(data)["metrics"]
    assert metrics["transcript_word_error_rate"] == 0.5
    assert metrics["on_screen_text_character_error_rate"] == 0.0
    assert metrics["timestamp_mean_absolute_error_seconds"] == 0.5
    assert metrics["evidence_support_rate"] == 0.5
    assert metrics["evidence_unsupported_count"] == 1
    assert metrics["source_classification_accuracy"] == 1.0
    assert metrics["dimension_mean_absolute_error"] == 1.0
    assert metrics["dimension_scores_within_one_point"] == 1
    assert metrics["mean_processing_seconds"] == 12.0
