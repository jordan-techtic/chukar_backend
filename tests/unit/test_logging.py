"""Unit tests for centralized logging."""

import json
import logging

import pytest

import app.core.logging as logging_module
from app.core.config import Settings
from app.core.log_handlers import JsonLogFormatter, resolve_log_level
from app.core.logging import get_logger, logging_is_configured, setup_logging


@pytest.fixture(autouse=True)
def reset_logging_state():
    """Reset root handlers between tests."""
    yield
    root = logging.getLogger()
    root.handlers.clear()
    logging.getLogger("app.core.logging").handlers.clear()
    logging_module._CONFIGURED = False


def test_resolve_log_level_defaults_unknown_to_info() -> None:
    """Unknown LOG_LEVEL values map to INFO."""
    assert resolve_log_level("NOT_A_LEVEL") == logging.INFO
    assert resolve_log_level("DEBUG") == logging.DEBUG


def test_setup_logging_respects_log_level() -> None:
    """LOG_LEVEL controls the root logger level."""
    settings = Settings(log_level="WARNING", log_destination="stdout", environment="test")
    setup_logging(settings)
    assert logging.getLogger().level == logging.WARNING
    assert logging_is_configured() is True


def test_json_formatter_outputs_structured_record() -> None:
    """JSON logs include service metadata for aggregation."""
    formatter = JsonLogFormatter(service_name="chukar-backend", environment="test")
    record = logging.LogRecord(
        name="app.test",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="hello",
        args=(),
        exc_info=None,
    )
    parsed = json.loads(formatter.format(record))
    assert parsed["message"] == "hello"
    assert parsed["service"] == "chukar-backend"
    assert parsed["environment"] == "test"
    assert parsed["level"] == "INFO"


def test_get_logger_returns_named_logger() -> None:
    """get_logger returns loggers under configured hierarchy."""
    settings = Settings(log_level="INFO", log_destination="stdout")
    setup_logging(settings)
    log = get_logger("app.services.example")
    log.info("configured", extra={"feature": "logging"})
    assert log.name == "app.services.example"