"""Unit tests for log handler factory."""

import sys
from unittest.mock import MagicMock

from app.core.config import Settings
from app.core.log_handlers import build_log_handlers


def test_cloudwatch_destination_uses_watchtower_when_configured() -> None:
    """CloudWatch handler is wired when group name is set."""
    settings = Settings(
        log_destination="cloudwatch",
        cloudwatch_log_group="/chukar/backend",
        cloudwatch_log_stream="test-stream",
        environment="test",
    )
    mock_handler = MagicMock()
    fake_watchtower = MagicMock()
    fake_watchtower.CloudWatchLogHandler.return_value = mock_handler
    previous = sys.modules.get("watchtower")
    sys.modules["watchtower"] = fake_watchtower
    try:
        handlers = build_log_handlers(settings)
    finally:
        if previous is None:
            sys.modules.pop("watchtower", None)
        else:
            sys.modules["watchtower"] = previous
    assert handlers == [mock_handler]
    fake_watchtower.CloudWatchLogHandler.assert_called_once()
    assert mock_handler.setFormatter.called


def test_cloudwatch_without_group_falls_back_to_stdout() -> None:
    """Missing log group falls back to stdout JSON logging."""
    settings = Settings(log_destination="cloudwatch", cloudwatch_log_group=None)
    handlers = build_log_handlers(settings)
    assert len(handlers) == 1
    assert handlers[0].__class__.__name__ == "StreamHandler"