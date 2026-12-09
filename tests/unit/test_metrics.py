"""Unit tests for Prometheus monitoring setup."""

import pytest
from fastapi.testclient import TestClient

import app.core.logging as logging_module
from app.core.config import get_bootstrap_settings, get_settings
from app.main import create_app


@pytest.fixture(autouse=True)
def reset_settings_cache():
    """Clear settings cache between tests."""
    yield
    get_bootstrap_settings.cache_clear()
    get_settings.cache_clear()
    logging_module._CONFIGURED = False


def test_metrics_hidden_when_monitoring_disabled(monkeypatch: pytest.MonkeyPatch) -> None:
    """Metrics route is not exposed when MONITORING_ENABLED is false."""
    monkeypatch.setenv("MONITORING_ENABLED", "false")
    get_settings.cache_clear()
    app = create_app()
    with TestClient(app) as client:
        response = client.get("/metrics")
    assert response.status_code == 404


def test_metrics_exposed_when_monitoring_enabled(monkeypatch: pytest.MonkeyPatch) -> None:
    """Metrics endpoint returns Prometheus text when monitoring is enabled."""
    monkeypatch.setenv("MONITORING_ENABLED", "true")
    get_settings.cache_clear()
    app = create_app()
    with TestClient(app) as client:
        client.get("/health")
        response = client.get("/metrics")
    assert response.status_code == 200
    assert "http_request" in response.text