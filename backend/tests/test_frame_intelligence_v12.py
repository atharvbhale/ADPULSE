import subprocess
from pathlib import Path

import pytest
from PIL import Image
from io import BytesIO

from app.schemas.creative_analysis import CreativeAnalysisResult, EvidenceItem
from app.services.frame_intelligence import FrameSample, extract_video_frames, sample_timestamps
from app.services.analyzers import GeminiCreativeAnalyzer


def test_sample_timestamps_are_bounded_sorted_and_span_video():
    timestamps = sample_timestamps(30.0)
    assert 4 <= len(timestamps) <= 16
    assert timestamps == sorted(timestamps)
    assert all(0 <= value < 30 for value in timestamps)
    assert timestamps[0] < 3
    assert timestamps[-1] > 27


def test_sample_timestamps_reject_invalid_duration():
    assert sample_timestamps(0) == []
    assert sample_timestamps(float("nan")) == []


def test_extract_video_frames_returns_small_timestamped_samples(tmp_path):
    video_path = tmp_path / "sample.mp4"
    try:
        subprocess.run(
            [
                "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
                "-f", "lavfi", "-i", "testsrc2=size=320x180:rate=12:duration=4",
                "-c:v", "libx264", "-pix_fmt", "yuv420p", str(video_path),
            ],
            capture_output=True, timeout=30, check=True,
        )
    except (FileNotFoundError, subprocess.SubprocessError):
        pytest.skip("FFmpeg with libx264 is not available in this test environment")

    result = extract_video_frames(video_path, 4.0, max_frames=8)
    assert 1 <= len(result.samples) <= 8
    assert result.to_metadata()["frame_count"] == len(result.samples)
    assert result.to_metadata()["status"] in {"completed", "partial"}
    assert result.samples == sorted(result.samples, key=lambda item: item.timestamp_seconds)
    for sample in result.samples:
        assert sample.frame_id.startswith("F")
        assert sample.timestamp_seconds >= 0
        assert len(sample.sha256) == 64
        with Image.open(BytesIO(sample.jpeg_bytes)) as image:
            assert image.width <= 640 and image.height <= 640


def test_frame_samples_override_model_timestamps_and_reject_unknown_evidence_refs():
    result = CreativeAnalysisResult(
        summary="A sample analysis",
        evidence=[
            EvidenceItem(claim="Visible product", frame_id="F01"),
            EvidenceItem(claim="Unsupported frame ref", frame_id="F99"),
        ],
    )
    sample = FrameSample(
        frame_id="F01",
        timestamp_seconds=7.25,
        jpeg_bytes=b"not-used-by-this-test",
        sha256="a" * 64,
        width=320,
        height=180,
    )

    updated = GeminiCreativeAnalyzer._apply_frame_samples(
        result,
        [sample],
        {"status": "completed", "frame_count": 1},
    )

    assert len(updated.frame_observations) == 1
    assert updated.frame_observations[0].frame_id == "F01"
    assert updated.frame_observations[0].timestamp_seconds == 7.25
    assert updated.evidence[0].start_seconds == 7.25
    assert updated.evidence[0].frame_id == "F01"
    assert updated.evidence[1].frame_id is None


def test_hook_sampling_is_dense_in_first_three_seconds():
    timestamps = sample_timestamps(30.0)
    hook_samples = [value for value in timestamps if value < 3.0]
    assert len(hook_samples) >= 4
    assert timestamps[-1] > 27
    assert timestamps == sorted(set(timestamps))
