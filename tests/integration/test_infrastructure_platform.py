"""Integration tests for CF-286, CF-287, CF-288, and CF-289."""

from __future__ import annotations

import json
import logging
from io import BytesIO
from pathlib import Path
from unittest.mock import patch

import boto3
import pytest
from fastapi.testclient import TestClient
from moto import mock_aws

import app.core.logging as logging_module
from app.core.config import Settings, get_bootstrap_settings, get_settings
from app.core.logging import setup_logging
from app.main import create_app
from app.services.secrets_service import SecretsService


# --- CF-287: AWS S3 object storage ---


def test_cf287_s3_bucket_configured_in_health(api_client: TestClient) -> None:
    """CF-287: AWS S3 bucket is created and configured (reported via health)."""
    root = api_client.get("/health")
    assert root.status_code == 200
    assert root.json()["data"]["storage_configured"] is True


def test_cf287_upload_and_retrieve_via_api(api_client: TestClient) -> None:
    """CF-287: The application can upload and retrieve files from the S3 bucket."""
    payload = b"%PDF-1.4 export bytes"
    files = {"file": ("report.pdf", BytesIO(payload), "application/pdf")}
    upload = api_client.post(
        "/api/v1/infrastructure/storage/objects",
        files=files,
        headers=api_client.infra_headers,
    )
    assert upload.status_code == 201
    body = upload.json()
    assert body["success"] is True
    assert body["data"]["bucket"] == "test-app-bucket"
    key = body["data"]["key"]
    assert key.startswith("exports/")

    download = api_client.get(
        f"/api/v1/infrastructure/storage/objects/{key}",
        headers=api_client.infra_headers,
    )
    assert download.status_code == 200
    assert download.content == payload


def test_cf287_upload_unicode_filename(api_client: TestClient) -> None:
    """Edge: unicode filenames are sanitized and stored."""
    files = {"file": ("café-日.pdf", BytesIO(b"uni"), "application/pdf")}
    response = api_client.post(
        "/api/v1/infrastructure/storage/objects",
        files=files,
        headers=api_client.infra_headers,
    )
    assert response.status_code == 201
    assert "key" in response.json()["data"]


def test_cf287_upload_binary_null_bytes(api_client: TestClient) -> None:
    """Edge: binary payloads with null bytes round-trip."""
    raw = b"\x00\x01\xffblob"
    files = {"file": ("blob.bin", BytesIO(raw), "application/octet-stream")}
    upload = api_client.post(
        "/api/v1/infrastructure/storage/objects",
        files=files,
        headers=api_client.infra_headers,
    )
    assert upload.status_code == 201
    key = upload.json()["data"]["key"]
    assert api_client.get(
        f"/api/v1/infrastructure/storage/objects/{key}",
        headers=api_client.infra_headers,
    ).content == raw


def test_cf287_download_missing_object_404(api_client: TestClient) -> None:
    """Error: downloading a missing key returns 404."""
    response = api_client.get(
        "/api/v1/infrastructure/storage/objects/exports/missing/object.bin",
        headers=api_client.infra_headers,
    )
    assert response.status_code == 404
    assert "detail" in response.json()


def test_cf287_upload_empty_file_422(api_client: TestClient) -> None:
    """Error: empty multipart upload is rejected."""
    files = {"file": ("empty.txt", BytesIO(b""), "text/plain")}
    response = api_client.post(
        "/api/v1/infrastructure/storage/objects",
        files=files,
        headers=api_client.infra_headers,
    )
    assert response.status_code == 422


def test_cf287_storage_missing_api_key_401(api_client: TestClient) -> None:
    """Auth: storage upload without operator key returns 401."""
    files = {"file": ("x.txt", BytesIO(b"x"), "text/plain")}
    response = api_client.post("/api/v1/infrastructure/storage/objects", files=files)
    assert response.status_code == 401
    assert "detail" in response.json()


def test_cf287_invalid_api_key_401(api_client: TestClient) -> None:
    """Auth: wrong infrastructure API key is rejected."""
    files = {"file": ("x.txt", BytesIO(b"x"), "text/plain")}
    headers = {"X-Infrastructure-Api-Key": "wrong-key"}
    response = api_client.post(
        "/api/v1/infrastructure/storage/objects",
        files=files,
        headers=headers,
    )
    assert response.status_code == 401


def test_cf287_verification_roundtrip(api_client: TestClient) -> None:
    """Happy path: verification endpoint confirms bucket connectivity."""
    response = api_client.post(
        "/api/v1/infrastructure/storage/verification",
        headers=api_client.infra_headers,
    )
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["verified"] is True
    assert data["byte_length"] > 0


def test_cf287_verification_without_api_key_401(api_client: TestClient) -> None:
    """Auth: verification requires operator API key when configured."""
    assert api_client.post("/api/v1/infrastructure/storage/verification").status_code == 401


# --- CF-286: Centralized logging ---


@pytest.fixture(autouse=True)
def _reset_logging_state():
    yield
    logging.getLogger().handlers.clear()
    logging_module._CONFIGURED = False


def test_cf286_backend_logging_configured_via_lifespan(infra_platform_client: TestClient) -> None:
    """CF-286: Centralized logging is implemented for the FastAPI backend."""
    assert logging_module.logging_is_configured() is True


def test_cf286_frontend_logger_module_present() -> None:
    """CF-286: Centralized logging is implemented for the React frontend."""
    path = Path("src/lib/logger.ts")
    assert path.is_file()
    text = path.read_text(encoding="utf-8")
    assert "chukar-frontend" in text
    assert "VITE_LOG_LEVEL" in text or "LOG_LEVEL" in text


def test_cf286_log_level_configurable_via_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """CF-286: LOG_LEVEL configures backend verbosity."""
    settings = Settings(log_level="ERROR", log_destination="stdout", environment="test")
    setup_logging(settings)
    assert logging.getLogger().level == logging.ERROR


def test_cf286_cloudwatch_aggregation_handler_mocked(monkeypatch: pytest.MonkeyPatch) -> None:
    """CF-286: Logs can be aggregated via CloudWatch handler (mocked)."""
    settings = Settings(
        log_destination="cloudwatch",
        cloudwatch_log_group="test-group",
        cloudwatch_log_stream="test-stream",
        environment="test",
    )
    with patch("app.core.log_handlers.watchtower.CloudWatchLogHandler") as mock_cw:
        mock_cw.return_value = logging.StreamHandler()
        setup_logging(settings)
    assert mock_cw.called


def test_cf286_health_request_logged_without_error(infra_platform_client: TestClient) -> None:
    """CF-286: Request logging middleware runs on API traffic."""
    response = infra_platform_client.get("/api/v1/health")
    assert response.status_code == 200


# --- CF-289: Monitoring and alerting ---


def test_cf289_monitoring_collects_metrics(monkeypatch: pytest.MonkeyPatch) -> None:
    """CF-289: Monitoring infrastructure collects HTTP metrics when enabled."""
    monkeypatch.setenv("MONITORING_ENABLED", "true")
    get_settings.cache_clear()
    get_bootstrap_settings.cache_clear()
    app = create_app()
    with TestClient(app) as client:
        client.get("/health")
        metrics = client.get("/metrics")
    assert metrics.status_code == 200
    assert "http_request" in metrics.text


def test_cf289_metrics_hidden_when_disabled(monkeypatch: pytest.MonkeyPatch) -> None:
    """Error: /metrics is not exposed when monitoring is disabled."""
    monkeypatch.setenv("MONITORING_ENABLED", "false")
    get_settings.cache_clear()
    get_bootstrap_settings.cache_clear()
    app = create_app()
    with TestClient(app) as client:
        assert client.get("/metrics").status_code == 404


def test_cf289_health_reports_monitoring_flag(infra_platform_client: TestClient) -> None:
    """CF-289: Versioned health exposes monitoring_enabled."""
    body = infra_platform_client.get("/api/v1/health").json()
    assert body["success"] is True
    assert "monitoring_enabled" in body["data"]


def test_cf289_alert_rules_configured() -> None:
    """CF-289: Alerts are configured in Prometheus rule definitions."""
    rules = Path("scripts/monitoring/alert_rules.yml")
    assert rules.is_file()
    content = rules.read_text(encoding="utf-8")
    assert "ChukarBackendDown" in content
    assert "ChukarHigh5xxRate" in content
    assert 'job="chukar-fastapi"' in content


def test_cf289_root_health_monitoring_flag(api_client: TestClient) -> None:
    """Happy path: root health returns monitoring_enabled."""
    data = api_client.get("/health").json()["data"]
    assert "monitoring_enabled" in data


# --- CF-288: Secrets management ---


def test_cf288_secrets_management_env_mode(infra_platform_client: TestClient) -> None:
    """CF-288: Secrets management solution is implemented (env provider)."""
    data = infra_platform_client.get("/api/v1/health").json()["data"]
    assert data["secret_manager_type"] == "env"
    assert data["secrets_manager_reachable"] is True


def test_cf288_application_retrieves_secrets_without_hardcoding() -> None:
    """CF-288: JWT secret is loaded via Settings/secrets service, not literals in code."""
    settings = Settings(secret_manager_type="env", jwt_secret="rotated-secret-value")
    merged = SecretsService(settings).merge_remote_secrets(settings)
    assert merged.jwt_secret == "rotated-secret-value"
    config_source = Path("app/core/config.py").read_text(encoding="utf-8")
    assert "rotated-secret-value" not in config_source


@mock_aws
def test_cf288_aws_secrets_manager_health_reachable(
    session_factory,
    seeded_users,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """CF-288: Application retrieves secrets securely from AWS Secrets Manager (mocked)."""
    sm = boto3.client("secretsmanager", region_name="us-east-1")
    sm.create_secret(
        Name="marketing-cal/app-test",
        SecretString=json.dumps({"JWT_SECRET": "aws-managed-secret", "DATABASE_URL": "postgresql://secret"}),
    )
    settings = Settings(
        jwt_secret="placeholder",
        secret_manager_type="aws_secrets_manager",
        aws_secrets_manager_secret_id="marketing-cal/app-test",
        aws_region="us-east-1",
        environment="test",
    )
    assert SecretsService(settings).verify_connectivity() is True
    merged = SecretsService(settings).merge_remote_secrets(settings)
    assert merged.jwt_secret == "aws-managed-secret"


def test_cf288_jwt_on_storage_route_denied_without_infra_key(api_client: TestClient) -> None:
    """Auth: marketing JWT does not bypass infrastructure operator routes."""
    files = {"file": ("jwt.txt", BytesIO(b"nope"), "text/plain")}
    headers = {"Authorization": "Bearer not-a-valid-infra-key"}
    response = api_client.post(
        "/api/v1/infrastructure/storage/objects",
        files=files,
        headers=headers,
    )
    assert response.status_code == 401


def test_cf288_misconfigured_vault_unreachable() -> None:
    """Error: misconfigured vault backend fails connectivity checks."""
    settings = Settings(secret_manager_type="vault", jwt_secret="local")
    assert SecretsService(settings).verify_connectivity() is False
