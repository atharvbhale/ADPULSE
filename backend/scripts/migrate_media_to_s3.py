"""Copy existing local ADPULSE media into the configured private S3 bucket.

Run this before switching an existing production database from local storage to
S3. It preserves the original storage_name keys and verifies SHA-256 on both
sides. It does not change database rows or delete source files.
"""
from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path
import sys

BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))

from sqlalchemy import select

from app.core.config import settings
from app.core.database import SessionLocal
from app.models.analysis import AdMediaAsset
from app.services.media_storage import MediaStorageError, iter_media, media_exists, save_media


def digest_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def digest_remote(storage_name: str) -> str:
    digest = hashlib.sha256()
    for chunk in iter_media(storage_name):
        digest.update(chunk)
    return digest.hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description="Migrate ADPULSE media files to private S3-compatible object storage.")
    parser.add_argument("--source-dir", required=True, type=Path, help="Directory containing the existing MEDIA_DIR files.")
    args = parser.parse_args()

    if settings.media_storage_backend.casefold() != "s3":
        parser.error("Set MEDIA_STORAGE_BACKEND=s3 and configure the S3 credentials before running this script.")
    if not args.source_dir.is_dir():
        parser.error(f"Source media directory does not exist: {args.source_dir}")

    copied = 0
    skipped = 0
    failures = 0

    with SessionLocal() as db:
        assets = db.scalars(select(AdMediaAsset).order_by(AdMediaAsset.id.asc())).all()
        print(f"Found {len(assets)} media asset record(s).")

        for asset in assets:
            source = args.source_dir / asset.storage_name
            if not source.is_file():
                print(f"MISSING  asset_id={asset.id} file={source}")
                failures += 1
                continue

            payload = source.read_bytes()
            actual_digest = digest_bytes(payload)
            if len(payload) != asset.byte_size or actual_digest != asset.sha256:
                print(f"CHECKSUM  asset_id={asset.id} local file does not match database metadata")
                failures += 1
                continue

            try:
                if media_exists(asset.storage_name):
                    remote_digest = digest_remote(asset.storage_name)
                    if remote_digest != asset.sha256:
                        print(f"CONFLICT  asset_id={asset.id} object exists but checksum differs; not overwriting")
                        failures += 1
                        continue
                    skipped += 1
                    print(f"SKIP     asset_id={asset.id} already present and verified")
                    continue

                save_media(asset.storage_name, payload, asset.mime_type)
                remote_digest = digest_remote(asset.storage_name)
                if remote_digest != asset.sha256:
                    print(f"VERIFY   asset_id={asset.id} uploaded object checksum mismatch")
                    failures += 1
                    continue
                copied += 1
                print(f"COPIED   asset_id={asset.id} bytes={asset.byte_size}")

            except (MediaStorageError, OSError) as exc:
                print(f"ERROR    asset_id={asset.id} {type(exc).__name__}: {exc}")
                failures += 1

    print(f"Completed: copied={copied}, already_verified={skipped}, failures={failures}")
    print("Source files were not modified or deleted.")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
