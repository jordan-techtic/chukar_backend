"""Unit tests for JWT auth dependencies."""

import uuid

import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from app.core.security import create_access_token, create_refresh_token
from app.dependencies.auth import get_current_principal
from app.exceptions.handlers import register_exception_handlers
from app.schemas.auth import AuthenticatedPrincipal


@pytest.fixture
def auth_client() -> TestClient:
    """Minimal app exposing a protected route."""
    app = FastAPI()
    register_exception_handlers(app)

    @app.get("/protected")
    def protected_route(
        principal: AuthenticatedPrincipal = Depends(get_current_principal),
    ) -> dict[str, str]:
        return {"user_id": str(principal.user_id)}

    return TestClient(app)


def test_missing_credentials_returns_401(auth_client: TestClient) -> None:
    """Requests without Bearer token are rejected."""
    response = auth_client.get("/protected")
    assert response.status_code == 401
    body = response.json()
    assert body["detail"]
    assert body["error"]["code"] == "UNAUTHORIZED"


def test_valid_token_returns_principal(auth_client: TestClient) -> None:
    """Valid JWT allows access."""
    user_id = uuid.uuid4()
    token = create_access_token(str(user_id))
    response = auth_client.get("/protected", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200
    assert response.json()["user_id"] == str(user_id)


def test_refresh_token_rejected_as_access(auth_client: TestClient) -> None:
    """Only type=access tokens authenticate API calls."""
    token = create_refresh_token(str(uuid.uuid4()))
    response = auth_client.get("/protected", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 401
