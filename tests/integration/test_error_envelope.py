"""Integration tests for global error envelopes."""

from fastapi.testclient import TestClient

from app.main import create_app


def test_validation_error_returns_detail_envelope() -> None:
    """Missing required multipart file produces 422 detail envelope."""
    with TestClient(create_app()) as client:
        response = client.post("/api/v1/infrastructure/storage/objects")
    assert response.status_code == 422
    body = response.json()
    assert "detail" in body


def test_root_health_returns_200() -> None:
    """Legacy root health endpoint remains available for probes."""
    with TestClient(create_app()) as client:
        response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["success"] is True