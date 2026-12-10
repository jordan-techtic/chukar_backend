"""Pytest fixtures."""

from __future__ import annotations

pytest_plugins = ["tests.conftest_marketing"]

import os

import pytest

from app.core.config import Settings, get_settings


@pytest.fixture(autouse=True)
def _clear_settings_cache() -> None:
    """Ensure JWT and settings caches do not leak between tests."""
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture(autouse=True)
def _test_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """Pin environment for hermetic tests."""
    monkeypatch.setenv("JWT_SECRET", "test-secret-key-32chars-minimum!!")
    monkeypatch.setenv("ENVIRONMENT", "testing")
    monkeypatch.setenv("DATABASE_URL", os.environ.get("TEST_DATABASE_URL", "sqlite://"))
    get_settings.cache_clear()


@pytest.fixture
def test_settings() -> Settings:
    """Settings for unit tests."""
    return get_settings()