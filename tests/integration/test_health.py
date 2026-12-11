"""Integration tests for health and OpenAPI."""

from fastapi.testclient import TestClient


def test_get_health_returns_200(api_client: TestClient) -> None:
    """GET /api/v1/health returns 200 with success envelope."""
    response = api_client.get("/api/v1/health")
    assert response.status_code == 200
    body = response.json()
    assert body["success"] is True
    assert body["data"]["status"] == "ok"
    assert body["data"]["database"] in {"connected", "unavailable"}


def test_swagger_docs_reachable(api_client: TestClient) -> None:
    """OpenAPI schema and Swagger UI are exposed."""
    openapi = api_client.get("/openapi.json")
    assert openapi.status_code == 200
    assert "/api/v1/health" in openapi.json()["paths"]

    docs = api_client.get("/docs")
    assert docs.status_code == 200