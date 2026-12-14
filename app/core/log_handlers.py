"""Logging handler factory: stdout or AWS CloudWatch Logs (CF-286)."""

import logging
import socket
import sys

from app.core.config import Settings
from app.core.logging import JsonLogFormatter


def resolve_log_level(level_name: str | None) -> int:
    """Map LOG_LEVEL to a logging level; unknown values fall back to INFO."""
    value = getattr(logging, (level_name or "INFO").strip().upper(), None)
    return value if isinstance(value, int) else logging.INFO


def _stdout_handler(formatter: logging.Formatter) -> logging.Handler:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(formatter)
    return handler


def build_log_handlers(settings: Settings) -> tuple[list[logging.Handler], list[str]]:
    """Build handlers for ``LOG_DESTINATION``.

    Returns:
        (handlers, warnings). Warnings must be logged by the caller *after* the
        handlers are attached (see ``configure_logging``).

    ``cloudwatch`` always keeps a stdout handler too, so logs still reach the container
    runtime if CloudWatch delivery fails. The log group must already exist (Terraform
    creates it); the app role needs only logs:CreateLogStream / logs:PutLogEvents.
    """
    formatter = JsonLogFormatter(environment=settings.environment)
    handlers: list[logging.Handler] = [_stdout_handler(formatter)]
    warnings: list[str] = []

    if settings.log_destination != "cloudwatch":
        return handlers, warnings

    if not settings.cloudwatch_log_group:
        warnings.append(
            "LOG_DESTINATION=cloudwatch but CLOUDWATCH_LOG_GROUP is unset; logging to stdout only."
        )
        return handlers, warnings

    try:
        import boto3
        import watchtower
    except ImportError:
        warnings.append(
            "LOG_DESTINATION=cloudwatch but watchtower/boto3 is not installed; "
            "logging to stdout only."
        )
        return handlers, warnings

    try:
        cloudwatch = watchtower.CloudWatchLogHandler(
            log_group_name=settings.cloudwatch_log_group,
            log_stream_name=settings.cloudwatch_log_stream or socket.gethostname(),
            boto3_client=boto3.client("logs", region_name=settings.aws_region),
            create_log_group=False,
            use_queues=True,
        )
    except Exception as exc:  # credential/region errors must not stop the app booting
        warnings.append(
            f"Could not initialise CloudWatch logging ({type(exc).__name__}: {exc}); "
            "logging to stdout only."
        )
        return handlers, warnings

    cloudwatch.setFormatter(formatter)
    handlers.append(cloudwatch)
    return handlers, warnings
