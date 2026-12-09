"""Pytest fixtures."""

import os

import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.db.session import reset_engine_cache
from app.main import create_app

pytest_plugins = ["tests.conftest_marketing"]


@pytest.fixture(autouse=True)
def _test_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """Use safe defaults for hermetic tests (in-memory SQLite unless TEST_DATABASE_URL set)."""
    monkeypatch.setenv(
        "JWT_SECRET",
        os.environ.get("JWT_SECRET", "test-secret-key-32chars-minimum!!"),
    )
    monkeypatch.setenv(
        "DATABASE_URL",
        os.environ.get("TEST_DATABASE_URL", "sqlite+pysqlite:///:memory:"),
    )
    monkeypatch.setenv("RATE_LIMIT_PER_MINUTE", "10000")
    get_settings.cache_clear()
    reset_engine_cache()


@pytest.fixture
def api_client() -> TestClient:
    """FastAPI test client for the application."""
    return TestClient(create_app())
