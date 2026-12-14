"""CF-289: /metrics is token protected, hidden from OpenAPI, or disabled."""

import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.main import create_app

TOKEN = "metrics-token-for-tests-0123456789"


def _client(monkeypatch: pytest.MonkeyPatch, **env: str) -> TestClient:
    monkeypatch.setenv("DOCS_ENABLED", "true")
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    get_settings.cache_clear()
    return TestClient(create_app())


def test_metrics_absent_when_monitoring_disabled(monkeypatch: pytest.MonkeyPatch) -> None:
    client = _client(monkeypatch, MONITORING_ENABLED="false", METRICS_TOKEN=TOKEN)
    assert client.get("/metrics").status_code == 404


def test_metrics_disabled_without_token(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("METRICS_TOKEN", raising=False)
    client = _client(monkeypatch, MONITORING_ENABLED="true")
    assert client.get("/metrics").status_code == 404


def test_metrics_requires_bearer_token(monkeypatch: pytest.MonkeyPatch) -> None:
    client = _client(monkeypatch, MONITORING_ENABLED="true", METRICS_TOKEN=TOKEN)
    client.get("/api/v1/health")

    assert client.get("/metrics").status_code == 401
    wrong = client.get("/metrics", headers={"Authorization": "Bearer nope"})
    assert wrong.status_code == 401

    ok = client.get("/metrics", headers={"Authorization": f"Bearer {TOKEN}"})
    assert ok.status_code == 200
    assert "http_request" in ok.text


def test_metrics_not_in_openapi_schema(monkeypatch: pytest.MonkeyPatch) -> None:
    client = _client(monkeypatch, MONITORING_ENABLED="true", METRICS_TOKEN=TOKEN)
    assert "/metrics" not in client.get("/openapi.json").json()["paths"]
