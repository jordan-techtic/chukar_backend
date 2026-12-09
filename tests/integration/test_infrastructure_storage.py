"""Integration tests for storage HTTP API."""

from io import BytesIO


def test_health_reports_storage_configured(api_client) -> None:
    """Health endpoint exposes storage configuration flag."""
    response = api_client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    assert body["data"]["storage_configured"] is True


def test_upload_and_download_via_api(api_client) -> None:
    """Application can upload and retrieve files through the API."""
    files = {"file": ("verify.txt", BytesIO(b"hello-s3"), "text/plain")}
    upload = api_client.post(
        "/api/v1/infrastructure/storage/objects",
        files=files,
        headers=api_client.infra_headers,
    )
    assert upload.status_code == 201
    upload_body = upload.json()
    assert upload_body["success"] is True
    key = upload_body["data"]["key"]

    download = api_client.get(
        f"/api/v1/infrastructure/storage/objects/{key}",
        headers=api_client.infra_headers,
    )
    assert download.status_code == 200
    assert download.content == b"hello-s3"


def test_verification_endpoint(api_client) -> None:
    """Round-trip verification endpoint succeeds."""
    response = api_client.post(
        "/api/v1/infrastructure/storage/verification",
        headers=api_client.infra_headers,
    )
    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    assert body["data"]["verified"] is True


def test_upload_empty_file_returns_422(api_client) -> None:
    """Empty uploads are rejected with validation error envelope."""
    files = {"file": ("empty.txt", BytesIO(b""), "text/plain")}
    response = api_client.post(
        "/api/v1/infrastructure/storage/objects",
        files=files,
        headers=api_client.infra_headers,
    )
    assert response.status_code == 422
    body = response.json()
    assert "detail" in body


def test_upload_without_api_key_returns_401(api_client) -> None:
    """Storage routes reject requests without the operator API key when configured."""
    files = {"file": ("deny.txt", BytesIO(b"no-key"), "text/plain")}
    response = api_client.post("/api/v1/infrastructure/storage/objects", files=files)
    assert response.status_code == 401
