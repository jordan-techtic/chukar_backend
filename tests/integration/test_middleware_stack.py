"""Middleware ordering, rate limiting and request logging behaviour."""

import logging
from collections import deque

import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.main import create_app
from app.middleware.rate_limit import RateLimitMiddleware

ORIGIN = "http://localhost:3000"


def _client(monkeypatch: pytest.MonkeyPatch, limit: int) -> TestClient:
    monkeypatch.setenv("RATE_LIMIT_PER_MINUTE", str(limit))
    monkeypatch.setenv("CORS_ORIGINS", ORIGIN)
    get_settings.cache_clear()
    return TestClient(create_app(), raise_server_exceptions=False)


def test_cors_is_outermost_middleware() -> None:
    app = create_app()
    names = [m.cls.__name__ for m in app.user_middleware]
    # user_middleware[0] is the outermost layer.
    assert names[0] == "CORSMiddleware"
    assert names.index("RequestLoggingMiddleware") < names.index("RateLimitMiddleware")


def test_rate_limited_response_carries_cors_headers(monkeypatch: pytest.MonkeyPatch) -> None:
    client = _client(monkeypatch, limit=1)
    headers = {"Origin": ORIGIN}
    assert client.get("/api/v1/health/live", headers=headers).status_code == 200
    limited = client.get("/api/v1/health/live", headers=headers)
    assert limited.status_code == 429
    assert limited.headers.get("access-control-allow-origin") == ORIGIN
    assert limited.headers.get("x-request-id")


def test_preflight_not_rate_limited(monkeypatch: pytest.MonkeyPatch) -> None:
    client = _client(monkeypatch, limit=1)
    preflight_headers = {
        "Origin": ORIGIN,
        "Access-Control-Request-Method": "POST",
        "Access-Control-Request-Headers": "authorization,content-type",
    }
    for _ in range(5):
        response = client.options("/api/v1/health/live", headers=preflight_headers)
        assert response.status_code == 200
    assert client.get("/api/v1/health/live").status_code == 200


def test_rate_limiter_evicts_expired_client_keys() -> None:
    limiter = RateLimitMiddleware(app=None, settings=get_settings())
    limiter._hits["1.2.3.4"] = deque([0.0])
    limiter._hits["5.6.7.8"] = deque()
    limiter._hits["9.9.9.9"] = deque([20.0])
    limiter._sweep(window_start=10.0)
    assert list(limiter._hits) == ["9.9.9.9"]


def test_request_id_header_echoed_or_generated(api_client: TestClient) -> None:
    generated = api_client.get("/api/v1/health/live")
    assert generated.headers.get("x-request-id")
    echoed = api_client.get("/api/v1/health/live", headers={"X-Request-ID": "abc-123"})
    assert echoed.headers["x-request-id"] == "abc-123"
    unsafe = api_client.get("/api/v1/health/live", headers={"X-Request-ID": "bad id\nx"})
    assert unsafe.headers["x-request-id"] != "bad id\nx"


def test_unhandled_exception_is_logged(caplog: pytest.LogCaptureFixture) -> None:
    app = create_app()

    @app.get("/api/v1/_test/boom")
    def boom() -> None:
        raise RuntimeError("boom")

    client = TestClient(app, raise_server_exceptions=False)
    # create_app() reconfigures root handlers, so attach caplog directly afterwards.
    request_logger = logging.getLogger("app.middleware.request_logging")
    request_logger.addHandler(caplog.handler)
    try:
        with caplog.at_level(logging.INFO, logger="app.middleware.request_logging"):
            response = client.get("/api/v1/_test/boom")
    finally:
        request_logger.removeHandler(caplog.handler)
    assert response.status_code == 500
    assert any(
        "path=/api/v1/_test/boom" in record.getMessage() and "status=500" in record.getMessage()
        for record in caplog.records
    )
