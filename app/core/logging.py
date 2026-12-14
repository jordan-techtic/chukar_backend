"""Structured JSON logging configuration (CF-286).

Every record is emitted as one JSON object per line, e.g.::

    {"timestamp": "2026-12-14T10:00:00.123+00:00", "level": "INFO", "logger": "app.x",
     "message": "...", "service": "chukar-backend", "environment": "production",
     "request_id": "3f2a..."}

Handlers (stdout or CloudWatch) are built by ``app.core.log_handlers``.
"""

import json
import logging
from contextvars import ContextVar
from datetime import UTC, datetime

from app.core.config import Settings

SERVICE_NAME = "chukar-backend"

# Current request id; set by app.middleware.request_context (or any request middleware).
request_id_ctx: ContextVar[str | None] = ContextVar("request_id", default=None)

_STANDARD_RECORD_ATTRS = frozenset(
    vars(logging.LogRecord("", 0, "", 0, "", (), None)).keys()
) | {"message", "asctime", "color_message"}


class JsonLogFormatter(logging.Formatter):
    """Format log records as single-line JSON for log aggregators."""

    def __init__(self, service: str = SERVICE_NAME, environment: str | None = None) -> None:
        super().__init__()
        self._service = service
        self._environment = environment

    def format(self, record: logging.LogRecord) -> str:
        """Serialize a log record to a JSON string."""
        payload: dict[str, object] = {
            "timestamp": datetime.fromtimestamp(record.created, tz=UTC).isoformat(
                timespec="milliseconds"
            ),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "service": self._service,
        }
        if self._environment:
            payload["environment"] = self._environment
        request_id = getattr(record, "request_id", None) or request_id_ctx.get()
        if request_id:
            payload["request_id"] = request_id
        if record.exc_info and record.exc_info[0] is not None:
            payload["exc_info"] = self.formatException(record.exc_info)
        elif record.exc_text:
            payload["exc_info"] = record.exc_text
        if record.stack_info:
            payload["stack_info"] = self.formatStack(record.stack_info)
        for key, value in record.__dict__.items():
            if key not in _STANDARD_RECORD_ATTRS and key not in payload:
                payload[key] = value
        return json.dumps(payload, default=str, ensure_ascii=False)


def configure_logging(settings: Settings) -> None:
    """Configure the root logger with JSON handlers for the configured destination.

    Warnings produced while building handlers (e.g. CloudWatch fallback) are logged
    only after the new handlers are attached, so they are not lost.
    """
    from app.core.log_handlers import build_log_handlers, resolve_log_level

    handlers, warnings = build_log_handlers(settings)
    root = logging.getLogger()
    for old in list(root.handlers):
        root.removeHandler(old)
        try:
            old.flush()
            old.close()
        except Exception:  # pragma: no cover - best effort on reconfigure
            pass
    for handler in handlers:
        root.addHandler(handler)
    root.setLevel(resolve_log_level(settings.log_level))
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)
    # Keep the AWS SDK from logging its own CloudWatch calls (feedback loop/noise).
    for noisy in ("botocore", "boto3", "urllib3", "watchtower"):
        logging.getLogger(noisy).setLevel(logging.WARNING)
    bootstrap = logging.getLogger(__name__)
    for message in warnings:
        bootstrap.warning(message)


def get_logger(name: str) -> logging.Logger:
    """Return a module logger."""
    return logging.getLogger(name)
