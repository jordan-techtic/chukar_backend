"""Integration tests for global error responses."""

from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel, Field

from app.exceptions.domain import NotFoundError
from app.exceptions.handlers import register_exception_handlers
from app.main import create_app


class _ProbeBody(BaseModel):
    count: int = Field(..., ge=1)


def test_not_found_returns_detail_envelope(api_client: TestClient) -> None:
    """Unknown routes return 404 with detail."""
    response = api_client.get("/api/v1/this-route-does-not-exist")
    assert response.status_code == 404
    body = response.json()
    assert "detail" in body


def test_validation_returns_422_detail() -> None:
    """Validation errors use the standard envelope."""
    app = create_app()

    @app.post("/api/v1/_test/validation-probe")
    def validation_probe(body: _ProbeBody) -> dict[str, bool]:
        return {"ok": True}

    client = TestClient(app)
    response = client.post("/api/v1/_test/validation-probe", json={"count": 0})
    assert response.status_code == 422
    body = response.json()
    assert body["error"]["code"] == "VALIDATION_ERROR"
    assert body["detail"]


def test_app_error_handler_shape() -> None:
    """Domain errors include detail and stable codes."""
    app = FastAPI()
    register_exception_handlers(app)

    @app.get("/raise-not-found")
    def raise_not_found() -> None:
        raise NotFoundError("Resource missing.", code="NOT_FOUND")

    client = TestClient(app)
    response = client.get("/raise-not-found")
    assert response.status_code == 404
    body = response.json()
    assert body["detail"] == "Resource missing."
    assert body["error"]["code"] == "NOT_FOUND"