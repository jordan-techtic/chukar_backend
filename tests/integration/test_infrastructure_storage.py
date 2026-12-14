"""CF-287: storage HTTP API — auth always required, size/type limits, streaming download."""

from io import BytesIO

import boto3
import pytest
from fastapi.testclient import TestClient
from moto import mock_aws
from sqlalchemy.orm import Session

from app.clients.s3_client import S3Client
from app.core.config import get_settings
from app.db.session import get_db
from app.dependencies.storage import get_storage_service
from app.main import create_app
from app.services.storage_service import StorageService

BUCKET = "chukar-api-test-bucket"
API_KEY = "infra-api-key-for-tests-0123456789abcdef"
BASE = "/api/v1/infrastructure/storage"


def _make_client(monkeypatch: pytest.MonkeyPatch, session: Session, **env: str) -> TestClient:
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "testing")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "testing")
    monkeypatch.setenv("S3_BUCKET_NAME", BUCKET)
    monkeypatch.setenv("STORAGE_MAX_UPLOAD_BYTES", "2048")
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    get_settings.cache_clear()

    s3 = boto3.client("s3", region_name="us-east-1")
    s3.create_bucket(Bucket=BUCKET)

    def override_get_db():
        yield session

    def override_storage() -> StorageService:
        settings = get_settings()
        return StorageService(settings, s3_client=S3Client(settings, client=s3))

    app = create_app()
    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_storage_service] = override_storage
    return TestClient(app)


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch, marketing_tables, marketing_session: Session):
    with mock_aws():
        yield _make_client(monkeypatch, marketing_session, INFRASTRUCTURE_API_KEY=API_KEY)


@pytest.fixture
def client_without_key(monkeypatch: pytest.MonkeyPatch, marketing_tables, marketing_session):
    monkeypatch.delenv("INFRASTRUCTURE_API_KEY", raising=False)
    with mock_aws():
        yield _make_client(monkeypatch, marketing_session)


KEY_HEADERS = {"X-Infrastructure-Api-Key": API_KEY}


def _file(content: bytes = b"hello-s3", name: str = "note.txt", ctype: str = "text/plain"):
    return {"file": (name, BytesIO(content), ctype)}


def test_upload_and_download_with_api_key(client: TestClient) -> None:
    upload = client.post(f"{BASE}/objects", files=_file(), headers=KEY_HEADERS)
    assert upload.status_code == 201, upload.text
    data = upload.json()["data"]
    assert data["key"].startswith("uploads/") and data["size_bytes"] == 8

    download = client.get(f"{BASE}/objects/{data['key']}", headers=KEY_HEADERS)
    assert download.status_code == 200
    assert download.content == b"hello-s3"
    assert download.headers["content-disposition"].startswith("attachment;")
    assert download.headers["x-content-type-options"] == "nosniff"


def test_marketing_member_jwt_can_upload(client: TestClient, member_headers) -> None:
    response = client.post(f"{BASE}/objects", files=_file(), headers=member_headers)
    assert response.status_code == 201


def test_other_role_forbidden(client: TestClient, viewer_headers) -> None:
    response = client.post(f"{BASE}/objects", files=_file(), headers=viewer_headers)
    assert response.status_code == 403


def test_inactive_user_unauthorized(client: TestClient, inactive_headers) -> None:
    response = client.post(f"{BASE}/objects", files=_file(), headers=inactive_headers)
    assert response.status_code == 401


@pytest.mark.parametrize("headers", [{}, {"X-Infrastructure-Api-Key": "wrong-key"}])
def test_missing_or_wrong_key_is_401(client: TestClient, headers) -> None:
    assert client.post(f"{BASE}/objects", files=_file(), headers=headers).status_code == 401
    assert client.get(f"{BASE}/objects/uploads/x/y.txt", headers=headers).status_code == 401
    assert client.post(f"{BASE}/verification", headers=headers).status_code == 401


def test_no_unauthenticated_mode_when_key_unset(client_without_key: TestClient) -> None:
    """Without INFRASTRUCTURE_API_KEY (any environment) requests are still rejected."""
    assert client_without_key.post(f"{BASE}/objects", files=_file()).status_code == 401
    assert client_without_key.post(f"{BASE}/verification").status_code == 401
    assert client_without_key.post(f"{BASE}/verification", headers=KEY_HEADERS).status_code == 401


def test_short_configured_key_is_not_accepted(
    monkeypatch: pytest.MonkeyPatch, marketing_tables, marketing_session
) -> None:
    with mock_aws():
        client = _make_client(monkeypatch, marketing_session, INFRASTRUCTURE_API_KEY="short")
        response = client.post(
            f"{BASE}/verification", headers={"X-Infrastructure-Api-Key": "short"}
        )
    assert response.status_code == 401


def test_verification_requires_api_key_not_jwt(client: TestClient, member_headers) -> None:
    assert client.post(f"{BASE}/verification", headers=member_headers).status_code == 401
    ok = client.post(f"{BASE}/verification", headers=KEY_HEADERS)
    assert ok.status_code == 200 and ok.json()["data"]["verified"] is True


def test_oversized_upload_is_413(client: TestClient) -> None:
    response = client.post(f"{BASE}/objects", files=_file(b"x" * 2049), headers=KEY_HEADERS)
    assert response.status_code == 413
    assert response.json()["error"]["code"] == "PAYLOAD_TOO_LARGE"


def test_body_far_over_limit_rejected_by_content_length(client: TestClient) -> None:
    response = client.post(f"{BASE}/objects", files=_file(b"x" * 200_000), headers=KEY_HEADERS)
    assert response.status_code == 413


def test_disallowed_content_type_is_422(client: TestClient) -> None:
    response = client.post(
        f"{BASE}/objects",
        files=_file(b"<svg onload=alert(1)>", "x.svg", "image/svg+xml"),
        headers=KEY_HEADERS,
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "UNSUPPORTED_MEDIA_TYPE"


def test_empty_file_is_422(client: TestClient) -> None:
    response = client.post(f"{BASE}/objects", files=_file(b""), headers=KEY_HEADERS)
    assert response.status_code == 422


def test_missing_file_field_is_422(client: TestClient) -> None:
    response = client.post(f"{BASE}/objects", data={"x": "y"}, headers=KEY_HEADERS)
    assert response.status_code == 422


def test_download_missing_and_invalid_keys(client: TestClient) -> None:
    missing = client.get(f"{BASE}/objects/uploads/abc/missing.pdf", headers=KEY_HEADERS)
    assert missing.status_code == 404
    outside = client.get(f"{BASE}/objects/healthchecks/abc/probe.bin", headers=KEY_HEADERS)
    assert outside.status_code == 422
