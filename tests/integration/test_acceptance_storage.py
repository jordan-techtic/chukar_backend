"""Acceptance tests for CF-287 S3 storage (moto-mocked)."""

from io import BytesIO


def test_cf287_health_reports_storage_configured(api_client) -> None:
    """CF-287: Application reports S3 configuration."""
    response = api_client.get("/health")
    assert response.status_code == 200
    assert api_client.get("/api/v1/health").json()["data"]["storage_configured"] is True


def test_cf287_upload_and_download_roundtrip(api_client) -> None:
    """CF-287: Upload and retrieve files via API."""
    files = {"file": ("ac.txt", BytesIO(b"acceptance"), "text/plain")}
    upload = api_client.post(
        "/api/v1/infrastructure/storage/objects",
        files=files,
        headers=api_client.infra_headers,
    )
    assert upload.status_code == 201
    key = upload.json()["data"]["key"]
    download = api_client.get(
        f"/api/v1/infrastructure/storage/objects/{key}",
        headers=api_client.infra_headers,
    )
    assert download.status_code == 200
    assert download.content == b"acceptance"


def test_cf287_verification_endpoint(api_client) -> None:
    """CF-287: Storage verification round-trip succeeds."""
    response = api_client.post(
        "/api/v1/infrastructure/storage/verification",
        headers=api_client.infra_headers,
    )
    assert response.status_code == 200
    assert response.json()["data"]["verified"] is True
