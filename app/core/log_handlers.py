"""Logging handler factory for stdout and AWS CloudWatch aggregation."""

import logging
import socket
import sys
from datetime import UTC
from typing import Literal

from app.core.config import Settings

LogDestination = Literal["stdout", "cloudwatch"]

_STANDARD_LOG_RECORD_FIELDS = {
    "name",
    "msg",
    "args",
    "levelname",
    "levelno",
    "pathname",
    "filename",
    "module",
    "exc_info",
    "exc_text",
    "stack_info",
    "lineno",
    "funcName",
    "created",
    "msecs",
    "relativeCreated",
    "thread",
    "threadName",
    "processName",
    "process",
    "message",
    "taskName",
}


class JsonLogFormatter(logging.Formatter):
    """Format log records as single-line JSON for log aggregators."""

    def __init__(self, service_name: str, environment: str) -> None:
        super().__init__()
        self._service_name = service_name
        self._environment = environment

    def format(self, record: logging.LogRecord) -> str:
        """Serialize a log record to JSON."""
        import json
        from datetime import datetime

        payload: dict[str, object] = {
            "timestamp": datetime.fromtimestamp(record.created, tz=UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "service": self._service_name,
            "environment": self._environment,
        }
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        extras = {
            key: value
            for key, value in record.__dict__.items()
            if key not in _STANDARD_LOG_RECORD_FIELDS
        }
        if extras:
            payload["context"] = extras
        return json.dumps(payload, default=str)


def resolve_log_level(level_name: str) -> int:
    """
    Map a LOG_LEVEL string to a logging module level.

    Args:
        level_name: Level name such as INFO or DEBUG.

    Returns:
        Numeric logging level; defaults to INFO for unknown values.
    """
    normalized = (level_name or "INFO").upper()
    return getattr(logging, normalized, logging.INFO)


def build_log_handlers(settings: Settings) -> list[logging.Handler]:
    """
    Build handlers for centralized log aggregation.

    Args:
        settings: Application settings.

    Returns:
        List of configured logging handlers.
    """
    formatter = JsonLogFormatter(service_name="chukar-backend", environment=settings.environment)

    if settings.log_destination == "cloudwatch":
        if not settings.cloudwatch_log_group:
            stderr = logging.StreamHandler(sys.stderr)
            stderr.setFormatter(formatter)
            bootstrap = logging.getLogger("app.core.logging")
            bootstrap.warning(
                "LOG_DESTINATION=cloudwatch but CLOUDWATCH_LOG_GROUP is unset; using stdout.",
            )
            stdout = logging.StreamHandler(sys.stdout)
            stdout.setFormatter(formatter)
            return [stdout]

        try:
            import watchtower

            handler = watchtower.CloudWatchLogHandler(
                log_group=settings.cloudwatch_log_group,
                stream_name=settings.cloudwatch_log_stream or socket.gethostname(),
                use_queues=True,
                create_log_group=True,
            )
        except ImportError:
            stdout = logging.StreamHandler(sys.stdout)
            stdout.setFormatter(formatter)
            bootstrap = logging.getLogger("app.core.logging")
            bootstrap.error("watchtower is not installed; falling back to stdout logging.")
            return [stdout]
        handler.setFormatter(formatter)
        return [handler]

    stdout = logging.StreamHandler(sys.stdout)
    stdout.setFormatter(formatter)
    return [stdout]