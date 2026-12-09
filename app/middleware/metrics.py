"""Prometheus metrics instrumentation for the FastAPI application."""

from fastapi import FastAPI

from app.core.config import Settings
from app.core.logging import get_logger

logger = get_logger(__name__)

METRICS_ROUTE = "/metrics"


def setup_prometheus_metrics(app: FastAPI, settings: Settings) -> None:
    """
    Register Prometheus instrumentation when monitoring is enabled.

    Exposes a scrape endpoint at ``/metrics`` for Prometheus collectors.

    Args:
        app: FastAPI application instance.
        settings: Application settings including MONITORING_ENABLED.
    """
    if not settings.monitoring_enabled:
        logger.info("Prometheus monitoring is disabled (MONITORING_ENABLED=false).")
        return

    from prometheus_fastapi_instrumentator import Instrumentator

    instrumentator = Instrumentator(
        should_group_status_codes=True,
        should_ignore_untemplated=True,
        should_respect_env_var=False,
        excluded_handlers=[METRICS_ROUTE, "/health"],
    )
    instrumentator.instrument(app).expose(
        app,
        endpoint=METRICS_ROUTE,
        include_in_schema=True,
    )
    logger.info("Prometheus monitoring enabled at %s", METRICS_ROUTE)