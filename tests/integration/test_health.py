"""Integration tests for health probes and OpenAPI exposure."""

import pytest
from fastapi.testclient import TestClient

from app.api.v1.endpoints import health as health_endpoint
from app.core.config import get_settings
from app.main import create_app


@pytest.fixture
def db_down(monkeypatch: pytest.MonkeyPatch) -> None:
    """Simulate an unreachable database."""
    monkeypatch.setattr(health_endpoint, "check_database_connectivity", lambda: False)


def test_get_health_returns_200(api_client: TestClient) -> None:
    """GET /api/v1/health returns 200 with success envelope when the DB is up."""
    response = api_client.get("/api/v1/health")
    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    assert body["error"] is None
    assert body["data"]["status"] == "ok"
    assert body["data"]["database"] == "connected"


def test_get_health_returns_503_when_db_down(api_client: TestClient, db_down: None) -> None:
    """Legacy health keeps its envelope shape but fails the probe when the DB is down."""
    response = api_client.get("/api/v1/health")
    assert response.status_code == 503
    body = response.json()
    assert body["success"] is False
    assert body["error"]["code"] == "SERVICE_UNAVAILABLE"
    assert body["data"]["database"] == "unavailable"
    assert body["data"]["status"] != "ok"


def test_liveness_ok_even_when_db_down(api_client: TestClient, db_down: None) -> None:
    """Liveness never depends on the database."""
    response = api_client.get("/api/v1/health/live")
    assert response.status_code == 200
    assert response.json()["data"]["status"] == "ok"


def test_readiness_200_when_db_up(api_client: TestClient) -> None:
    response = api_client.get("/api/v1/health/ready")
    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    assert body["data"]["database"] == "connected"


def test_readiness_503_when_db_down(api_client: TestClient, db_down: None) -> None:
    response = api_client.get("/api/v1/health/ready")
    assert response.status_code == 503
    body = response.json()
    assert body["success"] is False
    assert body["error"]["code"] == "SERVICE_UNAVAILABLE"


def test_swagger_docs_reachable(api_client: TestClient) -> None:
    """OpenAPI schema and Swagger UI are exposed outside production."""
    openapi = api_client.get("/openapi.json")
    assert openapi.status_code == 200
    paths = openapi.json()["paths"]
    assert "/api/v1/health" in paths
    assert "/api/v1/health/live" in paths
    assert "/api/v1/health/ready" in paths

    docs = api_client.get("/docs")
    assert docs.status_code == 200


def test_docs_disabled_in_production(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ENVIRONMENT", "production")
    get_settings.cache_clear()
    client = TestClient(create_app())
    assert client.get("/openapi.json").status_code == 404
    assert client.get("/docs").status_code == 404
    assert client.get("/redoc").status_code == 404


def test_docs_can_be_enabled_in_production(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.setenv("DOCS_ENABLED", "true")
    get_settings.cache_clear()
    client = TestClient(create_app())
    assert client.get("/openapi.json").status_code == 200
