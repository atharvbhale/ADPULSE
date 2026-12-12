from pathlib import Path

import pytest

from app.core.config import settings
from app.services.media_storage import (
    iter_media,
    materialize_media,
    media_exists,
    parse_byte_range,
    save_media,
)


def test_local_media_round_trip_is_private_and_streamable(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "media_storage_backend", "local")
    monkeypatch.setattr(settings, "media_dir", tmp_path)

    payload = b"adpulse-test-media-content"
    save_media("test-asset.mp4", payload, "video/mp4")

    assert media_exists("test-asset.mp4") is True
    assert materialize_media("test-asset.mp4") == tmp_path / "test-asset.mp4"
    assert b"".join(iter_media("test-asset.mp4", chunk_size=5)) == payload


def test_local_media_missing_file_is_reported(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "media_storage_backend", "local")
    monkeypatch.setattr(settings, "media_dir", tmp_path)

    assert media_exists("missing.png") is False
    with pytest.raises(FileNotFoundError):
        materialize_media("missing.png")


@pytest.mark.parametrize("name", ["../escape.txt", "/absolute.txt", "", "subdir/file.png"])
def test_storage_rejects_paths_and_non_storage_names(name, tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "media_storage_backend", "local")
    monkeypatch.setattr(settings, "media_dir", tmp_path)

    with pytest.raises(ValueError):
        save_media(name, b"nope", "application/octet-stream")


def test_media_byte_range_parser_supports_closed_open_and_suffix_ranges():
    assert parse_byte_range("bytes=2-5", 10) == (2, 5)
    assert parse_byte_range("bytes=7-", 10) == (7, 9)
    assert parse_byte_range("bytes=-3", 10) == (7, 9)
    assert parse_byte_range("bytes=8-100", 10) == (8, 9)
    assert parse_byte_range(None, 10) is None


@pytest.mark.parametrize("header", ["bytes=10-", "bytes=5-2", "bytes=-0", "bytes=1-2,4-5", "items=1-2"])
def test_media_byte_range_parser_rejects_unsatisfiable_or_unsupported_ranges(header):
    with pytest.raises(ValueError):
        parse_byte_range(header, 10)
