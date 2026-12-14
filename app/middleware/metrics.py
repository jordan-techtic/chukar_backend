"""Prometheus metrics for the FastAPI app (CF-289).

``/metrics`` is exposed only when ``MONITORING_ENABLED=true`` **and** ``METRICS_TOKEN`` is
set; scrapers must send ``Authorization: Bearer <METRICS_TOKEN>``. The route is excluded
from the OpenAPI schema.
"""

import secrets

from fastapi import FastAPI, Request
from fastapi.responses import PlainTextResponse, Response

from app.core.config import Settings
from app.core.logging import get_logger

logger = get_logger(__name__)

METRICS_ROUTE = "/metrics"


def _bearer_token(request: Request) -> str | None:
    header = request.headers.get("authorization", "")
    scheme, _, token = header.partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        return None
    return token.strip()


def setup_prometheus_metrics(app: FastAPI, settings: Settings) -> bool:
    """Instrument the app and register a token-protected ``/metrics`` route.

    Returns:
        True when metrics were enabled.
    """
    if not settings.monitoring_enabled:
        return False
    expected = (settings.metrics_token or "").strip()
    if not expected:
        logger.warning("MONITORING_ENABLED=true but METRICS_TOKEN is unset; /metrics disabled.")
        return False

    from prometheus_client import CONTENT_TYPE_LATEST, REGISTRY, generate_latest
    from prometheus_fastapi_instrumentator import Instrumentator

    Instrumentator(
        should_group_status_codes=True,
        should_ignore_untemplated=True,
        should_respect_env_var=False,
        excluded_handlers=[METRICS_ROUTE, r".*/health.*"],
    ).instrument(app)

    @app.get(METRICS_ROUTE, include_in_schema=False)
    def metrics(request: Request) -> Response:
        token = _bearer_token(request)
        if token is None or not secrets.compare_digest(
            token.encode("utf-8"), expected.encode("utf-8")
        ):
            return PlainTextResponse(
                "Unauthorized", status_code=401, headers={"WWW-Authenticate": "Bearer"}
            )
        return Response(generate_latest(REGISTRY), media_type=CONTENT_TYPE_LATEST)

    logger.info("Prometheus metrics enabled at %s (bearer token required).", METRICS_ROUTE)
    return True
