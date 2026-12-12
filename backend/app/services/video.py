import json
import subprocess
from pathlib import Path
from typing import Any

from app.core.config import settings


def probe_video(path: Path) -> dict[str, Any]:
    """Read container/stream metadata. Reject malformed and out-of-policy videos."""
    try:
        completed = subprocess.run(
            [settings.ffprobe_path, "-v", "error", "-show_format", "-show_streams", "-of", "json", str(path)],
            capture_output=True, text=True, timeout=20, check=True,
        )
        payload = json.loads(completed.stdout)
    except FileNotFoundError as exc:
        raise RuntimeError("FFprobe is required for MP4 validation. Install FFmpeg and ensure ffprobe is on PATH.") from exc
    except (subprocess.SubprocessError, json.JSONDecodeError) as exc:
        raise ValueError("Video could not be decoded or its metadata could not be read.") from exc
    streams = payload.get("streams", [])
    video = next((s for s in streams if s.get("codec_type") == "video"), None)
    audio = next((s for s in streams if s.get("codec_type") == "audio"), None)
    if not video:
        raise ValueError("The uploaded MP4 does not contain a video stream.")
    try:
        duration = float(video.get("duration") or payload.get("format", {}).get("duration"))
    except (TypeError, ValueError):
        raise ValueError("Video duration is unavailable; the file may be malformed.")
    if duration <= 0 or duration > settings.max_video_duration_seconds:
        raise ValueError(f"Video duration must be between 0 and {settings.max_video_duration_seconds} seconds.")
    rate = video.get("avg_frame_rate") or video.get("r_frame_rate") or "0/1"
    try:
        numerator, denominator = rate.split("/")
        fps = float(numerator) / float(denominator) if float(denominator) else None
    except (ValueError, ZeroDivisionError):
        fps = None
    return {
        "duration_seconds": round(duration, 3),
        "width": int(video.get("width") or 0) or None,
        "height": int(video.get("height") or 0) or None,
        "frame_rate": round(fps, 3) if fps else None,
        "video_codec": video.get("codec_name"),
        "audio_codec": audio.get("codec_name") if audio else None,
        "has_audio": audio is not None,
        "pixel_format": video.get("pix_fmt"),
        "container": payload.get("format", {}).get("format_name"),
        "audio_sample_rate": int(audio.get("sample_rate")) if audio and audio.get("sample_rate") else None,
        "audio_channels": int(audio.get("channels")) if audio and audio.get("channels") else None,
    }
