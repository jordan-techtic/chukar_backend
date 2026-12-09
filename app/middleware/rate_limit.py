"""Simple in-memory rate limiting middleware."""

import time
from collections import defaultdict, deque

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from app.core.config import Settings


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Limit requests per client IP within a sliding one-minute window."""

    def __init__(self, app, settings: Settings) -> None:
        super().__init__(app)
        self._limit = settings.rate_limit_per_minute
        self._environment = (settings.environment or "").strip().lower()
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    async def dispatch(self, request: Request, call_next) -> Response:
        """Apply rate limiting before forwarding the request."""
        if self._limit <= 0 or self._environment == "development":
            return await call_next(request)

        client_ip = request.client.host if request.client else "unknown"
        now = time.monotonic()
        window_start = now - 60.0
        hits = self._hits[client_ip]
        while hits and hits[0] < window_start:
            hits.popleft()

        if len(hits) >= self._limit:
            return JSONResponse(
                status_code=429,
                content={
                    "success": False,
                    "message": "Too many requests.",
                    "error": {"code": "RATE_LIMIT_EXCEEDED", "details": None},
                    "detail": "Too many requests.",
                },
            )

        hits.append(now)
        return await call_next(request)