"""CF-287: StorageService against a moto-backed S3 bucket."""

import io

import boto3
import pytest
from moto import mock_aws

from app.clients.s3_client import S3Client
from app.core.config import Settings
from app.exceptions.infrastructure import (
    StorageConfigurationError,
    StorageNotFoundError,
    StoragePayloadTooLargeError,
    StorageValidationError,
)
from app.services.storage_service import StorageService

BUCKET = "chukar-test-bucket"


@pytest.fixture
def storage(monkeypatch: pytest.MonkeyPatch) -> StorageService:
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "testing")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "testing")
    with mock_aws():
        client = boto3.client("s3", region_name="us-east-1")
        client.create_bucket(Bucket=BUCKET)
        settings = Settings(
            environment="development",
            s3_bucket_name=BUCKET,
            storage_max_upload_bytes=1024,
        )
        yield StorageService(settings, s3_client=S3Client(settings, client=client))


def test_upload_and_download_roundtrip(storage: StorageService) -> None:
    result = storage.upload_bytes(
        b"%PDF-1.7 test", filename="cal.pdf", content_type="application/pdf"
    )
    assert result["key"].startswith("exports/") and result["key"].endswith("/cal.pdf")
    assert result["size_bytes"] == 13
    assert storage.download_bytes(result["key"]) == b"%PDF-1.7 test"
    assert storage.object_exists(result["key"]) is True


def test_verify_roundtrip_cleans_up(storage: StorageService) -> None:
    result = storage.verify_roundtrip(b"probe")
    assert result["verified"] is True and result["byte_length"] == 5
    assert result["key"].startswith("healthchecks/")
    listed = boto3.client("s3", region_name="us-east-1").list_objects_v2(Bucket=BUCKET)
    assert listed.get("KeyCount", 0) == 0


def test_rejects_oversized_upload(storage: StorageService) -> None:
    with pytest.raises(StoragePayloadTooLargeError):
        storage.upload_fileobj(io.BytesIO(b"x" * 1025), filename="a.txt", content_type="text/plain")


def test_rejects_empty_and_disallowed_types(storage: StorageService) -> None:
    with pytest.raises(StorageValidationError):
        storage.upload_fileobj(io.BytesIO(b""), filename="a.txt", content_type="text/plain")
    with pytest.raises(StorageValidationError):
        storage.upload_fileobj(
            io.BytesIO(b"<svg/>"), filename="a.svg", content_type="image/svg+xml"
        )
    with pytest.raises(StorageValidationError):
        storage.upload_fileobj(io.BytesIO(b"x"), filename="a", content_type=None)


def test_content_type_parameters_are_normalized(storage: StorageService) -> None:
    result = storage.upload_fileobj(
        io.BytesIO(b"hi"), filename="a.txt", content_type="Text/Plain; charset=utf-8"
    )
    assert result["content_type"] == "text/plain"


@pytest.mark.parametrize(
    "key",
    [
        "",
        "../etc/passwd",
        "uploads/../secret",
        "healthchecks/x/probe.bin",
        "other/x.pdf",
        "uploads//x",
    ],
)
def test_invalid_keys_rejected(storage: StorageService, key: str) -> None:
    with pytest.raises(StorageValidationError):
        storage.download_bytes(key)


def test_filename_is_sanitized() -> None:
    key = StorageService.build_key('../../evil "name".pdf')
    assert key.startswith("uploads/")
    assert ".." not in key and '"' not in key


def test_download_missing_raises_not_found(storage: StorageService) -> None:
    with pytest.raises(StorageNotFoundError):
        storage.download_bytes("uploads/00000000-0000-0000-0000-000000000000/missing.pdf")


def test_not_configured_raises() -> None:
    service = StorageService(Settings(environment="development", s3_bucket_name=None))
    with pytest.raises(StorageConfigurationError):
        service.upload_bytes(b"x", filename="a.pdf", content_type="application/pdf")
