"""Bounded, timestamped frame sampling for ADPULSE video analysis.

Frames are extracted from the original uploaded video with FFmpeg, reduced to
small JPEGs for multimodal analysis, and deduplicated with a lightweight
perceptual comparison. The original media is never modified.
"""
from __future__ import annotations

import hashlib
import math
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from PIL import Image, ImageChops, ImageStat
from io import BytesIO

from app.core.config import settings


@dataclass(frozen=True)
class FrameSample:
    frame_id: str
    timestamp_seconds: float
    jpeg_bytes: bytes
    sha256: str
    width: int
    height: int


@dataclass(frozen=True)
class FrameExtractionResult:
    samples: list[FrameSample]
    candidate_count: int
    discarded_duplicates: int
    method: str = "ffmpeg_uniform_candidates_perceptual_dedup_v1"
    warning: str | None = None

    def to_metadata(self) -> dict[str, Any]:
        return {
            "status": ("partial" if self.samples and self.warning else "completed") if self.samples else "unavailable",
            "method": self.method,
            "candidate_count": self.candidate_count,
            "frame_count": len(self.samples),
            "discarded_near_duplicates": self.discarded_duplicates,
            "timestamps_seconds": [sample.timestamp_seconds for sample in self.samples],
            "frame_ids": [sample.frame_id for sample in self.samples],
            "warning": self.warning,
        }


def sample_timestamps(duration_seconds: float, candidate_limit: int = 16) -> list[float]:
    """Sample the opening hook densely, then distribute remaining probes across the clip."""
    duration = float(duration_seconds)
    if not math.isfinite(duration) or duration <= 0 or candidate_limit < 1:
        return []

    count = min(candidate_limit, max(4, 6, int(math.ceil(duration / 2.5))))
    margin = min(0.04, duration / 20)

    if duration <= 3.0:
        usable = max(0.0, duration - 2 * margin)
        return [
            round(margin + usable * ((index + 0.5) / count), 3)
            for index in range(count)
        ]

    # Reserve up to six probes for the first three seconds: the hook often
    # contains rapid cuts and is strategically more important than uniform
    # sampling gives it credit for.
    hook_count = min(count, 6, max(2, count // 2))
    hook_end = min(3.0, duration)
    hook_usable = max(0.0, hook_end - 2 * margin)
    hook = [
        margin + hook_usable * ((index + 0.5) / hook_count)
        for index in range(hook_count)
    ]

    remainder_count = count - hook_count
    remainder_start = hook_end
    remainder_usable = max(0.0, duration - remainder_start - margin)
    remainder = [
        remainder_start + margin + remainder_usable * ((index + 0.5) / remainder_count)
        for index in range(remainder_count)
    ] if remainder_count else []

    return sorted({round(value, 3) for value in [*hook, *remainder] if 0 <= value < duration})


def _select_representative_candidates(candidates, max_frames: int):
    """Keep multiple hook samples while retaining coverage of the rest of the video."""
    if len(candidates) <= max_frames:
        return candidates
    if max_frames == 1:
        return [candidates[0]]

    hook = [item for item in candidates if item[0] < 3.0]
    rest = [item for item in candidates if item[0] >= 3.0]
    hook_keep = min(len(hook), max(2, min(3, max_frames // 2)))
    rest_keep = max_frames - hook_keep

    def evenly(items, count):
        if count <= 0 or not items:
            return []
        if count >= len(items):
            return items
        if count == 1:
            return [items[0]]
        indexes = [round(index * (len(items) - 1) / (count - 1)) for index in range(count)]
        return [items[index] for index in indexes]

    selected = evenly(hook, hook_keep) + evenly(rest, rest_keep)
    if len(selected) < max_frames:
        remaining = [item for item in candidates if item not in selected]
        selected.extend(evenly(remaining, max_frames - len(selected)))
    return sorted(selected[:max_frames], key=lambda item: item[0])


def _decode_small_gray(jpeg_bytes: bytes) -> Image.Image:
    with Image.open(BytesIO(jpeg_bytes)) as image:
        image.load()
        return image.convert("L").resize((24, 24), Image.Resampling.BILINEAR)


def _near_duplicate(left: Image.Image, right: Image.Image, threshold: float = 4.0) -> bool:
    difference = ImageChops.difference(left, right)
    return ImageStat.Stat(difference).mean[0] <= threshold


def _extract_one(path: Path, timestamp: float, timeout_seconds: int = 20) -> tuple[bytes, int, int]:
    command = [
        settings.ffmpeg_path,
        "-hide_banner", "-loglevel", "error", "-ss", f"{timestamp:.3f}",
        "-i", str(path), "-frames:v", "1",
        "-vf", "scale=640:640:force_original_aspect_ratio=decrease",
        "-q:v", "4", "-f", "image2pipe", "-vcodec", "mjpeg", "pipe:1",
    ]
    completed = subprocess.run(
        command, capture_output=True, timeout=timeout_seconds, check=True
    )
    data = completed.stdout
    if not data:
        raise ValueError(f"FFmpeg returned no frame at {timestamp:.3f}s")
    with Image.open(BytesIO(data)) as image:
        image.load()
        width, height = image.size
        if width < 1 or height < 1:
            raise ValueError("Extracted frame has invalid dimensions")
    return data, width, height


def extract_video_frames(
    path: Path,
    duration_seconds: float,
    *,
    max_frames: int = 8,
    candidate_limit: int = 16,
) -> FrameExtractionResult:
    """Extract representative frames and remove near-identical samples.

    Individual failed timestamps are skipped. A caller can continue whole-video
    analysis if extraction is unavailable; this service never deletes or alters
    the source asset.
    """
    if max_frames < 1:
        raise ValueError("max_frames must be at least one")
    timestamps = sample_timestamps(duration_seconds, candidate_limit)
    candidates: list[tuple[float, bytes, int, int, Image.Image]] = []
    failures = 0

    for timestamp in timestamps:
        try:
            data, width, height = _extract_one(path, timestamp)
            candidates.append((timestamp, data, width, height, _decode_small_gray(data)))
        except (OSError, subprocess.SubprocessError, ValueError):
            failures += 1

    unique: list[tuple[float, bytes, int, int, Image.Image]] = []
    duplicates = 0
    for candidate in candidates:
        # Compare against the most recent accepted image. This intentionally
        # removes adjacent static/near-static repeats while retaining the
        # temporal spread of the clip.
        if unique and _near_duplicate(unique[-1][4], candidate[4]):
            duplicates += 1
            continue
        unique.append(candidate)

    if len(unique) > max_frames:
        unique = _select_representative_candidates(unique, max_frames)

    samples = [
        FrameSample(
            frame_id=f"F{index + 1:02d}",
            timestamp_seconds=item[0],
            jpeg_bytes=item[1],
            sha256=hashlib.sha256(item[1]).hexdigest(),
            width=item[2],
            height=item[3],
        )
        for index, item in enumerate(unique)
    ]

    warning = None
    if failures:
        warning = f"{failures} of {len(timestamps)} candidate frame extractions were unavailable."
    if not samples and not warning:
        warning = "No representative frames could be extracted from this video."

    return FrameExtractionResult(
        samples=samples,
        candidate_count=len(timestamps),
        discarded_duplicates=duplicates,
        warning=warning,
    )
