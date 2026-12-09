#!/usr/bin/env python3
"""CLI verification that the application can upload and retrieve from S3."""

from app.core.config import Settings
from app.services.storage_service import StorageService


def main() -> None:
    """Run storage round-trip verification using environment configuration."""
    settings = Settings()
    service = StorageService(settings)
    result = service.verify_roundtrip(b"chukar-cli-storage-verification")
    print("Storage verification OK:", result)


if __name__ == "__main__":
    main()