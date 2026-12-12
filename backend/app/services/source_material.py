"""Deterministic helpers for captured source material and analysis provenance."""


def build_captured_copy_text(*fields: str | None) -> str:
    """Join only non-empty captured copy fields, preserving their exact text."""
    return "\n".join(
        value.strip()
        for value in fields
        if isinstance(value, str) and value.strip()
    )


def resolve_analysis_basis(*, has_video: bool, has_image: bool, has_copy: bool) -> str:
    """Describe the actual inputs used for an analysis, never empty placeholders."""
    if has_video:
        return "video_and_copy" if has_copy else "video"
    if has_image:
        return "image_and_copy" if has_copy else "image"
    return "copy_only" if has_copy else "unavailable"
