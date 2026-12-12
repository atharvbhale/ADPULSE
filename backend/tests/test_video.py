import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.services import video


def test_probe_video_extracts_stream_metadata(monkeypatch, tmp_path):
    payload = {
        "format": {"format_name": "mov,mp4,m4a"},
        "streams": [
            {"codec_type": "video", "codec_name": "h264", "width": 360, "height": 640,
             "avg_frame_rate": "30/1", "duration": "31.733", "pix_fmt": "yuv420p"},
            {"codec_type": "audio", "codec_name": "aac", "sample_rate": "48000", "channels": 2},
        ],
    }
    monkeypatch.setattr(video.subprocess, "run", lambda *a, **k: SimpleNamespace(stdout=json.dumps(payload)))
    metadata = video.probe_video(tmp_path / "creative.mp4")
    assert metadata["duration_seconds"] == 31.733
    assert metadata["width"] == 360
    assert metadata["height"] == 640
    assert metadata["frame_rate"] == 30.0
    assert metadata["has_audio"] is True
    assert metadata["audio_codec"] == "aac"


def test_probe_video_rejects_missing_video_stream(monkeypatch, tmp_path):
    monkeypatch.setattr(video.subprocess, "run", lambda *a, **k: SimpleNamespace(stdout=json.dumps({"streams": []})))
    with pytest.raises(ValueError, match="does not contain a video stream"):
        video.probe_video(tmp_path / "audio-only.mp4")


def test_timeline_schema_rejects_negative_timestamps():
    from app.schemas.creative_analysis import TimelineEvent
    with pytest.raises(Exception):
        TimelineEvent(start_seconds=-0.1, end_seconds=1, event_type="scene")
