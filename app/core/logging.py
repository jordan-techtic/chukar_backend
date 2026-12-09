"""Centralized logging configuration for the FastAPI backend."""

import logging

from app.core.config import Settings
from app.core.log_handlers import build_log_handlers, resolve_log_level

_CONFIGURED = False
UVICORN_LOGGER_NAMES = ("uvicorn", "uvicorn.error", "uvicorn.access")


def setup_logging(settings: Settings) -> None:
    """
    Configure application and server loggers for centralized aggregation.

    Uses LOG_LEVEL for verbosity and LOG_DESTINATION for stdout vs CloudWatch.

    Args:
        settings: Application settings.
    """
    global _CONFIGURED
    level = resolve_log_level(settings.log_level)
    handlers = build_log_handlers(settings)

    root = logging.getLogger()
    root.handlers.clear()
    root.setLevel(level)
    for handler in handlers:
        root.addHandler(handler)

    for logger_name in UVICORN_LOGGER_NAMES:
        server_logger = logging.getLogger(logger_name)
        server_logger.handlers.clear()
        server_logger.propagate = True
        server_logger.setLevel(level)

    logging.getLogger("app").setLevel(level)
    _CONFIGURED = True


def get_logger(name: str) -> logging.Logger:
    """
    Return a named logger under the application namespace.

    Args:
        name: Logger name, typically __name__ of the calling module.

    Returns:
        Configured logger instance.
    """
    return logging.getLogger(name)


def logging_is_configured() -> bool:
    """Return whether setup_logging has been called."""
    return _CONFIGURED