"""Integration tests for CF-284 project setup acceptance criteria."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.db.session import check_database_connectivity
from app.main import create_app


def test_cf284_project_tree_exists() -> None:
    """CF-284: standard FastAPI layout is present at repo root."""
    root = Path(__file__).resolve().parents[2]
    required = [
        "app/main.py",
        "app/api/v1/router.py",
        "app/api/v1/endpoints",
        "app/services",
        "app/models",
        "app/db/migrations",
        "app/middleware",
        "tests",
    ]
    for rel in required:
        assert (root / rel).exists(), rel


def test_cf284_app_importable() -> None:
    """CF-284: ASGI application imports without error."""
    app = create_app()
    assert app.title


def test_cf284_health_openapi(api_client: TestClient) -> None:
    """CF-284: health returns 200 and OpenAPI schema is reachable."""
    health = api_client.get("/api/v1/health")
    assert health.status_code == 200
    assert health.json().get("success") is True
    openapi = api_client.get("/openapi.json")
    assert openapi.status_code == 200
    assert "paths" in openapi.json()


def test_cf284_env_example_documents_required_vars() -> None:
    """CF-284: .env.example lists database, port, CORS, and JWT settings."""
    root = Path(__file__).resolve().parents[2]
    text = (root / ".env.example").read_text(encoding="utf-8")
    for key in (
        "DATABASE_URL",
        "PORT",
        "CORS_ORIGINS",
        "JWT_SECRET",
        "JWT_ALGORITHM",
        "ACCESS_TOKEN_EXPIRE_MINUTES",
        "REFRESH_TOKEN_EXPIRE_DAYS",
    ):
        assert key in text


def test_cf284_database_connectivity_sqlite() -> None:
    """CF-284: connectivity helper succeeds on configured test database."""
    assert check_database_connectivity() is True
