"""Private media storage adapters.

Local filesystem storage remains the default for development and Docker Compose.
Production can use any S3-compatible provider (including Cloudflare R2). Object
keys remain the existing AdMediaAsset.storage_name values so database history
does not need a schema migration.
"""
from __future__ import annotations

import os
import re
import tempfile
from pathlib import Path
from typing import Iterator
from urllib.parse import quote

from app.core.config import settings

_SAFE_STORAGE_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,79}$")
_CHUNK_SIZE = 64 * 1024


class MediaStorageError(RuntimeError):
    """Raised when the configured media backend cannot serve an operation."""


def _validate_name(storage_name: str) -> str:
    name = Path(storage_name).name
    if name != storage_name or not _SAFE_STORAGE_NAME.fullmatch(name):
        raise ValueError("Invalid media storage name")
    return name


def _s3_client():
    try:
        import boto3
        from botocore.config import Config
    except ImportError as exc:  # pragma: no cover - dependency is installed in deployment images
        raise MediaStorageError("S3 media storage requires boto3") from exc

    return boto3.client(
        "s3",
        endpoint_url=settings.s3_endpoint_url,
        region_name=settings.s3_region,
        aws_access_key_id=settings.s3_access_key_id,
        aws_secret_access_key=settings.s3_secret_access_key,
        config=Config(
            signature_version="s3v4",
            retries={"max_attempts": 3, "mode": "standard"},
        ),
    )


def _object_key(storage_name: str) -> str:
    name = _validate_name(storage_name)
    prefix = settings.s3_prefix.strip("/")
    return f"{prefix}/{name}" if prefix else name


def save_media(storage_name: str, data: bytes, content_type: str) -> None:
    """Persist uploaded bytes; never makes objects public."""
    name = _validate_name(storage_name)
    if settings.media_storage_backend.casefold() == "local":
        settings.media_dir.mkdir(parents=True, exist_ok=True)
        target = settings.media_dir / name
        temporary = target.with_name(f".{target.name}.upload")
        try:
            temporary.write_bytes(data)
            os.replace(temporary, target)
        finally:
            temporary.unlink(missing_ok=True)
        return

    try:
        _s3_client().put_object(
            Bucket=settings.s3_bucket,
            Key=_object_key(name),
            Body=data,
            ContentType=content_type,
        )
    except Exception as exc:
        raise MediaStorageError("Unable to save media to object storage") from exc


def delete_media(storage_name: str) -> None:
    """Best-effort compensation after a database insert fails."""
    name = _validate_name(storage_name)
    if settings.media_storage_backend.casefold() == "local":
        (settings.media_dir / name).unlink(missing_ok=True)
        return
    try:
        _s3_client().delete_object(Bucket=settings.s3_bucket, Key=_object_key(name))
    except Exception:
        # Do not mask the original database/storage failure. Orphaned objects
        # can be reconciled safely by the deployment maintenance tooling.
        return


def media_exists(storage_name: str) -> bool:
    name = _validate_name(storage_name)
    if settings.media_storage_backend.casefold() == "local":
        return (settings.media_dir / name).is_file()
    try:
        from botocore.exceptions import ClientError
        _s3_client().head_object(Bucket=settings.s3_bucket, Key=_object_key(name))
        return True
    except ClientError as exc:
        code = str(exc.response.get("Error", {}).get("Code", ""))
        if code in {"404", "NoSuchKey", "NotFound"}:
            return False
        raise MediaStorageError("Unable to check object storage") from exc
    except Exception as exc:
        raise MediaStorageError("Unable to check object storage") from exc


def parse_byte_range(range_header: str | None, byte_size: int) -> tuple[int, int] | None:
    """Parse one RFC 7233 byte range; multiple ranges are intentionally unsupported."""
    if not range_header:
        return None
    if byte_size <= 0 or not range_header.startswith("bytes=") or "," in range_header:
        raise ValueError("Invalid or unsupported byte range")

    first, separator, last = range_header[6:].partition("-")
    if not separator:
        raise ValueError("Invalid byte range")
    try:
        if not first:
            suffix_length = int(last)
            if suffix_length <= 0:
                raise ValueError("Invalid suffix byte range")
            start = max(0, byte_size - suffix_length)
            end = byte_size - 1
        else:
            start = int(first)
            end = int(last) if last else byte_size - 1
    except ValueError as exc:
        raise ValueError("Invalid byte range") from exc

    if start < 0 or start >= byte_size or end < start:
        raise ValueError("Byte range is not satisfiable")
    return start, min(end, byte_size - 1)


def iter_media(
    storage_name: str,
    chunk_size: int = _CHUNK_SIZE,
    start: int = 0,
    end: int | None = None,
) -> Iterator[bytes]:
    """Yield an object in bounded chunks, optionally serving an HTTP byte range."""
    name = _validate_name(storage_name)
    if settings.media_storage_backend.casefold() == "local":
        path = settings.media_dir / name
        with path.open("rb") as source:
            source.seek(start)
            remaining = None if end is None else end - start + 1
            while remaining is None or remaining > 0:
                amount = chunk_size if remaining is None else min(chunk_size, remaining)
                chunk = source.read(amount)
                if not chunk:
                    break
                if remaining is not None:
                    remaining -= len(chunk)
                yield chunk
        return

    body = None
    try:
        args = {"Bucket": settings.s3_bucket, "Key": _object_key(name)}
        if start or end is not None:
            args["Range"] = f"bytes={start}-{end if end is not None else ''}"
        response = _s3_client().get_object(**args)
        body = response["Body"]
        remaining = None if end is None else end - start + 1
        while remaining is None or remaining > 0:
            amount = chunk_size if remaining is None else min(chunk_size, remaining)
            chunk = body.read(amount)
            if not chunk:
                break
            if remaining is not None:
                remaining -= len(chunk)
            yield chunk
    except Exception as exc:
        raise MediaStorageError("Unable to read media from object storage") from exc
    finally:
        if body is not None:
            body.close()


def media_response_headers(filename: str, content_length: int) -> dict[str, str]:
    safe_filename = Path(filename).name or "creative"
    return {
        "Content-Disposition": f"inline; filename*=UTF-8''{quote(safe_filename)}",
        "Content-Length": str(content_length),
        "Accept-Ranges": "bytes",
        "Cache-Control": "private, no-store",
        "X-Content-Type-Options": "nosniff",
    }


def materialize_media(storage_name: str) -> Path:
    """Return a local path for ffprobe/Gemini; S3 objects use an ephemeral cache.

    The cache is outside MEDIA_DIR so selecting S3 never accidentally writes
    durable media to the container filesystem. Unique storage names make
    cache entries immutable and safe to reuse across requests in one instance.
    """
    name = _validate_name(storage_name)
    if settings.media_storage_backend.casefold() == "local":
        path = settings.media_dir / name
        if not path.is_file():
            raise FileNotFoundError(name)
        return path

    cache_dir = Path(tempfile.gettempdir()) / "adpulse-media-cache"
    cache_dir.mkdir(parents=True, exist_ok=True)
    cached = cache_dir / name
    if cached.is_file():
        return cached

    partial = cached.with_name(f".{cached.name}.partial")
    try:
        _s3_client().download_file(settings.s3_bucket, _object_key(name), str(partial))
        os.replace(partial, cached)
    except Exception as exc:
        partial.unlink(missing_ok=True)
        # Preserve a 404 distinction for the API's existing missing-media UX.
        try:
            if not media_exists(name):
                raise FileNotFoundError(name) from exc
        except MediaStorageError:
            pass
        raise MediaStorageError("Unable to materialize media for analysis") from exc
    return cached
