"""Acceptance tests for platform tickets CF-284, CF-286, CF-288, CF-289."""

from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.logging import setup_logging
from app.main import create_app
from app.services.secrets_service import SecretsService
import logging


def test_cf284_root_health_returns_200(acceptance_client: TestClient) -> None:
    """CF-284: GET /health returns 200."""
    response = acceptance_client.get("/health")
    assert response.status_code == 200
    assert response.json()["success"] is True


def test_cf284_openapi_reachable(acceptance_client: TestClient) -> None:
    """CF-284: OpenAPI and Swagger are reachable."""
    assert acceptance_client.get("/openapi.json").status_code == 200
    assert acceptance_client.get("/docs").status_code == 200


def test_cf284_v1_health_database_connected(acceptance_client: TestClient) -> None:
    """CF-284: Versioned health verifies DB connectivity."""
    response = acceptance_client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json()["data"]["database"] == "connected"


def test_cf284_validation_error_envelope(acceptance_client: TestClient) -> None:
    """CF-284: Validation errors return {detail: ...} with 422."""
    response = acceptance_client.put(
        "/api/v1/marketing-team-member/profile",
        headers=acceptance_client.admin_headers,
        json={"first_name": "", "last_name": "X", "email": "not-an-email"},
    )
    assert response.status_code == 422
    assert "detail" in response.json()


def test_cf284_unauthorized_envelope(acceptance_client: TestClient) -> None:
    """CF-284: Missing auth returns 401 detail envelope."""
    response = acceptance_client.get("/api/v1/marketing-team-member/holidays")
    assert response.status_code == 401
    assert "detail" in response.json()


def test_cf284_not_found_envelope(acceptance_client: TestClient) -> None:
    """CF-284: Not found returns 404 detail envelope."""
    import uuid

    response = acceptance_client.get(
        f"/api/v1/marketing-team-member/holidays/{uuid.uuid4()}",
        headers=acceptance_client.admin_headers,
    )
    assert response.status_code == 404
    assert "detail" in response.json()


def test_cf286_log_level_configurable(monkeypatch: pytest.MonkeyPatch) -> None:
    """CF-286: LOG_LEVEL controls logging verbosity."""
    root = logging.getLogger()
    root.handlers.clear()
    settings = Settings(log_level="ERROR", log_destination="stdout", environment="test")
    setup_logging(settings)
    assert logging.getLogger().level == logging.ERROR


def test_cf286_cloudwatch_handler_path(monkeypatch: pytest.MonkeyPatch) -> None:
    """CF-286: CloudWatch destination wires watchtower handler (mocked)."""
    root = logging.getLogger()
    root.handlers.clear()
    settings = Settings(
        log_destination="cloudwatch",
        cloudwatch_log_group="test-group",
        cloudwatch_log_stream="test-stream",
        environment="test",
    )
    with patch("app.core.log_handlers.watchtower.CloudWatchLogHandler") as mock_handler:
        mock_handler.return_value = logging.StreamHandler()
        setup_logging(settings)
    assert mock_handler.called


def test_cf288_secrets_service_env_mode() -> None:
    """CF-288: Secrets management reads from environment settings."""
    settings = Settings(secret_manager_type="env", jwt_secret="from-env")
    merged = SecretsService(settings).merge_remote_secrets(settings)
    assert merged.jwt_secret == "from-env"


def test_cf289_metrics_endpoint_when_enabled(monkeypatch: pytest.MonkeyPatch) -> None:
    """CF-289: Monitoring exposes /metrics when MONITORING_ENABLED=true."""
    with TestClient(create_app()) as client:
        pass
    monkeypatch.setenv("MONITORING_ENABLED", "true")
    from app.core.config import get_bootstrap_settings, get_settings

    get_settings.cache_clear()
    get_bootstrap_settings.cache_clear()
    app = create_app()
    with TestClient(app) as client:
        response = client.get("/metrics")
    assert response.status_code == 200


def test_cf289_alert_rules_file_present() -> None:
    """CF-289: Alert rules are configured in repo."""
    rules = Path("scripts/monitoring/alert_rules.yml")
    assert rules.is_file()
    text = rules.read_text(encoding="utf-8")
    assert "ChukarBackendDown" in text
