"""CF-286: JSON log formatting, request id propagation and handler selection."""

import json
import logging
import sys
from unittest.mock import MagicMock

import pytest

from app.core.config import Settings
from app.core.log_handlers import build_log_handlers, resolve_log_level
from app.core.logging import JsonLogFormatter, configure_logging, request_id_ctx


def _settings(**overrides) -> Settings:
    return Settings(environment="development", **overrides)


def _record(msg: str = "hello %s", args=("world",), exc_info=None, **extra) -> logging.LogRecord:
    record = logging.LogRecord("app.test", logging.INFO, __file__, 10, msg, args, exc_info)
    for key, value in extra.items():
        setattr(record, key, value)
    return record


def test_formatter_emits_valid_json_with_core_fields() -> None:
    payload = json.loads(JsonLogFormatter(environment="staging").format(_record()))
    assert payload["message"] == "hello world"
    assert payload["level"] == "INFO"
    assert payload["logger"] == "app.test"
    assert payload["service"] == "chukar-backend"
    assert payload["environment"] == "staging"
    assert "timestamp" in payload
    assert "request_id" not in payload


def test_formatter_puts_exception_in_single_field() -> None:
    try:
        raise ValueError("boom")
    except ValueError:
        record = _record(exc_info=sys.exc_info())
    line = JsonLogFormatter().format(record)
    assert "\n" not in line  # one log event per line
    payload = json.loads(line)
    assert "ValueError: boom" in payload["exc_info"]


def test_formatter_includes_request_id_from_contextvar_and_extras() -> None:
    token = request_id_ctx.set("req-123")
    try:
        payload = json.loads(JsonLogFormatter().format(_record(user_id="u-1")))
    finally:
        request_id_ctx.reset(token)
    assert payload["request_id"] == "req-123"
    assert payload["user_id"] == "u-1"


def test_resolve_log_level_defaults_to_info() -> None:
    assert resolve_log_level("debug") == logging.DEBUG
    assert resolve_log_level("nonsense") == logging.INFO
    assert resolve_log_level(None) == logging.INFO


def test_stdout_destination_builds_single_stream_handler() -> None:
    handlers, warnings = build_log_handlers(_settings(log_destination="stdout"))
    assert len(handlers) == 1 and isinstance(handlers[0], logging.StreamHandler)
    assert warnings == []


def test_cloudwatch_destination_adds_watchtower_handler(monkeypatch: pytest.MonkeyPatch) -> None:
    fake_watchtower = MagicMock()
    fake_handler = MagicMock()
    fake_watchtower.CloudWatchLogHandler.return_value = fake_handler
    monkeypatch.setitem(sys.modules, "watchtower", fake_watchtower)
    fake_boto3 = MagicMock()
    monkeypatch.setitem(sys.modules, "boto3", fake_boto3)

    handlers, warnings = build_log_handlers(
        _settings(
            log_destination="cloudwatch",
            cloudwatch_log_group="/chukar/backend/test",
            cloudwatch_log_stream="stream-1",
            aws_region="eu-west-1",
        )
    )
    assert warnings == []
    assert handlers[-1] is fake_handler
    assert isinstance(handlers[0], logging.StreamHandler)  # stdout kept as a fallback
    kwargs = fake_watchtower.CloudWatchLogHandler.call_args.kwargs
    assert kwargs["log_group_name"] == "/chukar/backend/test"
    assert kwargs["log_stream_name"] == "stream-1"
    assert kwargs["create_log_group"] is False
    fake_boto3.client.assert_called_once_with("logs", region_name="eu-west-1")
    fake_handler.setFormatter.assert_called_once()


def test_cloudwatch_without_group_warns_after_handlers_attached(
    capsys: pytest.CaptureFixture[str],
) -> None:
    root = logging.getLogger()
    saved = (list(root.handlers), root.level)
    try:
        configure_logging(_settings(log_destination="cloudwatch", cloudwatch_log_group=None))
        out = capsys.readouterr().out.strip().splitlines()
    finally:
        for handler in list(root.handlers):
            root.removeHandler(handler)
        for handler in saved[0]:
            root.addHandler(handler)
        root.setLevel(saved[1])
    warning = json.loads(out[-1])
    assert warning["level"] == "WARNING"
    assert "CLOUDWATCH_LOG_GROUP is unset" in warning["message"]


def test_request_id_is_attached_to_logs_inside_a_request() -> None:
    from fastapi.testclient import TestClient

    from app.main import create_app

    app = create_app()
    lines: list[str] = []

    class _Collect(logging.Handler):
        def emit(self, record: logging.LogRecord) -> None:
            lines.append(JsonLogFormatter().format(record))

    @app.get("/_log_probe")
    def _probe() -> dict[str, bool]:
        logging.getLogger("app.probe").info("inside handler")
        return {"ok": True}

    probe_logger = logging.getLogger("app.probe")
    handler = _Collect()
    probe_logger.addHandler(handler)
    try:
        response = TestClient(app).get("/_log_probe", headers={"X-Request-ID": "abc-123"})
    finally:
        probe_logger.removeHandler(handler)
    assert response.status_code == 200
    assert json.loads(lines[-1])["request_id"] == "abc-123"
