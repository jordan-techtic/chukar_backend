"""Structured logging configuration."""

import logging
import sys

from app.core.config import Settings


class JsonLogFormatter(logging.Formatter):
    """Emit single-line log records suitable for aggregation."""

    def format(self, record: logging.LogRecord) -> str:
        """Format a log record as a structured line."""
        base = (
            f"timestamp={self.formatTime(record, self.datefmt)} "
            f"level={record.levelname} logger={record.name} "
            f"message={record.getMessage()}"
        )
        if record.exc_info and record.exc_info[0] is not None:
            base += f" exc_info={self.formatException(record.exc_info)}"
        return base


def configure_logging(settings: Settings) -> None:
    """Configure root logger level and handlers."""
    level = getattr(logging, settings.log_level.upper(), logging.INFO)
    root = logging.getLogger()
    root.handlers.clear()
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonLogFormatter())
    root.addHandler(handler)
    root.setLevel(level)
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)


def get_logger(name: str) -> logging.Logger:
    """Return a module logger."""
    return logging.getLogger(name)