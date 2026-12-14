"""Pytest fixtures."""

import os

# app.main builds the app at import time and Settings refuses to start outside
# development without a real JWT secret, so hermetic defaults must exist BEFORE
# importing the app. "staging" keeps production-like guards (rate limiter, JWT
# checks) active while leaving API docs enabled.
_TEST_JWT_SECRET = "test-secret-key-32chars-minimum!!"
os.environ.setdefault("ENVIRONMENT", "staging")
os.environ.setdefault("JWT_SECRET", _TEST_JWT_SECRET)

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.db.session import reset_engine_cache  # noqa: E402
from app.main import create_app  # noqa: E402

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
    monkeypatch.setenv("ENVIRONMENT", os.environ.get("ENVIRONMENT", "staging"))
    monkeypatch.delenv("DOCS_ENABLED", raising=False)
    get_settings.cache_clear()
    reset_engine_cache()


@pytest.fixture
def api_client() -> TestClient:
    """FastAPI test client for the application."""
    return TestClient(create_app())
