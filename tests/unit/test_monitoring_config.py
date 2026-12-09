"""Tests for monitoring configuration parsing."""

from app.core.config import Settings


def test_monitoring_enabled_parses_string_truthy_values() -> None:
    """MONITORING_ENABLED accepts common string boolean env formats."""
    assert Settings(monitoring_enabled="true").monitoring_enabled is True
    assert Settings(monitoring_enabled="1").monitoring_enabled is True
    assert Settings(monitoring_enabled="false").monitoring_enabled is False
    assert Settings(monitoring_enabled="0").monitoring_enabled is False