"""Unit tests for StorageService."""

import pytest

from app.exceptions.domain import StorageConfigurationError, StorageNotFoundError
from app.services.storage_service import StorageService


def test_upload_and_download_roundtrip(storage_service: StorageService) -> None:
    """Service uploads and downloads matching bytes."""
    payload = b"pdf-export-test"
    key = storage_service.build_export_key("calendar.pdf")
    storage_service.upload_bytes(key, payload, content_type="application/pdf")
    assert storage_service.download_bytes(key) == payload
    assert storage_service.object_exists(key) is True


def test_verify_roundtrip(storage_service: StorageService) -> None:
    """verify_roundtrip returns success metadata."""
    result = storage_service.verify_roundtrip(b"verify-me")
    assert result["verified"] is True
    assert result["byte_length"] == 9


def test_not_configured_raises() -> None:
    """Missing bucket name yields configuration error."""
    from app.core.config import Settings

    service = StorageService(Settings(s3_bucket_name=None))
    with pytest.raises(StorageConfigurationError):
        service.upload_bytes("exports/test.bin", b"x")


def test_download_missing_raises(storage_service: StorageService) -> None:
    """Missing key raises not found."""
    with pytest.raises(StorageNotFoundError):
        storage_service.download_bytes("exports/does-not-exist/file.bin")