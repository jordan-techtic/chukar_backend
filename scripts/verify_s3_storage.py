#!/usr/bin/env python3
"""Verify the app can write, read and delete an object in the configured S3 bucket.

Usage: python scripts/verify_s3_storage.py   (uses the same env/.env/secrets as the app)
"""

import sys

from app.core.config import load_settings
from app.exceptions.domain import AppError
from app.services.storage_service import StorageService


def main() -> int:
    """Run the storage round-trip probe; exit 1 on failure."""
    settings = load_settings()
    try:
        result = StorageService(settings).verify_roundtrip(b"chukar-cli-storage-verification")
    except AppError as exc:
        print(f"Storage verification FAILED: [{exc.code}] {exc.message}", file=sys.stderr)
        return 1
    print(f"Storage verification OK: bucket={settings.s3_bucket_name} {result}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
