"""Simple in-memory rate limiting middleware."""

import time
from collections import defaultdict, deque

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from app.core.config import Settings, get_settings


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Limit requests per client IP within a rolling minute window."""

    def __init__(self, app, settings: Settings | None = None) -> None:
        super().__init__(app)
        self._settings = settings or get_settings()
        self._requests: dict[str, deque[float]] = defaultdict(deque)

    async def dispatch(self, request: Request, call_next) -> Response:
        """Apply per-IP rate limiting."""
        if self._settings.rate_limit_per_minute <= 0:
            return await call_next(request)

        client_host = request.client.host if request.client else "unknown"
        now = time.monotonic()
        window_seconds = 60.0
        bucket = self._requests[client_host]
        while bucket and now - bucket[0] > window_seconds:
            bucket.popleft()
        if len(bucket) >= self._settings.rate_limit_per_minute:
            return JSONResponse(
                status_code=429,
                content={"detail": "Too many requests. Please try again later."},
            )
        bucket.append(now)
        return await call_next(request)