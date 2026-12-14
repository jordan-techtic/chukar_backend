"""CF-289: monitoring stack config files are well-formed and wired together."""

from pathlib import Path

import yaml

MONITORING = Path(__file__).resolve().parents[2] / "scripts" / "monitoring"


def _load(name: str) -> dict:
    return yaml.safe_load((MONITORING / name).read_text())


def test_prometheus_points_at_alertmanager_and_uses_bearer_token() -> None:
    config = _load("prometheus.yml")
    targets = config["alerting"]["alertmanagers"][0]["static_configs"][0]["targets"]
    assert targets == ["alertmanager:9093"]
    job = next(j for j in config["scrape_configs"] if j["job_name"] == "chukar-fastapi")
    assert job["authorization"]["credentials_file"] == "/run/secrets/metrics_token"


def test_alert_rules_use_grouped_status_labels() -> None:
    rules = [r for g in _load("alert_rules.yml")["groups"] for r in g["rules"]]
    names = {r["alert"] for r in rules}
    assert {"ChukarBackendDown", "ChukarHigh5xxRate", "ChukarHighRequestLatency"} <= names
    error_rule = next(r for r in rules if r["alert"] == "ChukarHigh5xxRate")
    assert 'status="5xx"' in error_rule["expr"]


def test_compose_has_alertmanager_and_no_default_grafana_credentials() -> None:
    compose = _load("docker-compose.monitoring.yml")
    services = compose["services"]
    assert "alertmanager" in services
    grafana_env = services["grafana"]["environment"]
    assert "admin" not in (grafana_env["GF_SECURITY_ADMIN_PASSWORD"] or "").lower().split(":-")
    assert grafana_env["GF_SECURITY_ADMIN_PASSWORD"].startswith("${GRAFANA_ADMIN_PASSWORD:?")
    assert set(compose["secrets"]) == {
        "metrics_token",
        "alert_smtp_password",
        "alert_slack_webhook_url",
    }


def test_alertmanager_template_has_email_and_slack_receivers() -> None:
    text = (MONITORING / "alertmanager" / "alertmanager.yml.tmpl").read_text()
    config = yaml.safe_load(text)
    receivers = {r["name"]: r for r in config["receivers"]}
    assert receivers["team-email"]["email_configs"][0]["to"] == "${ALERT_EMAIL_TO}"
    slack = receivers["team-critical"]["slack_configs"][0]
    assert slack["api_url_file"] == "/run/secrets/alert_slack_webhook_url"
    assert config["global"]["smtp_auth_password_file"] == "/run/secrets/alert_smtp_password"
