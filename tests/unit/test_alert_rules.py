"""Validate Prometheus alert rule definitions."""

from pathlib import Path


def test_alert_rules_define_critical_alerts() -> None:
    """Alert rules file includes down-target and error-rate alerts."""
    rules_path = Path(__file__).resolve().parents[2] / "scripts" / "monitoring" / "alert_rules.yml"
    content = rules_path.read_text(encoding="utf-8")
    assert "ChukarBackendDown" in content
    assert "ChukarHigh5xxRate" in content
    assert 'expr: up{job="chukar-fastapi"} == 0' in content