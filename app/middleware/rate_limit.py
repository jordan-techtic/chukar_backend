"""Simple in-memory rate limiting middleware."""

import time
from collections import deque

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from app.core.config import Settings

_WINDOW_SECONDS = 60.0
# Sweep stale client keys at most this often so idle IPs don't accumulate forever.
_SWEEP_INTERVAL_SECONDS = 60.0


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Limit requests per client IP within a sliding one-minute window."""

    def __init__(self, app, settings: Settings) -> None:
        super().__init__(app)
        self._limit = settings.rate_limit_per_minute
        self._environment = (settings.environment or "").strip().lower()
        self._hits: dict[str, deque[float]] = {}
        self._last_sweep = time.monotonic()

    def _sweep(self, window_start: float) -> None:
        """Drop clients whose hits have all expired (bounded memory)."""
        for key in list(self._hits):
            hits = self._hits[key]
            while hits and hits[0] < window_start:
                hits.popleft()
            if not hits:
                del self._hits[key]

    async def dispatch(self, request: Request, call_next) -> Response:
        """Apply rate limiting before forwarding the request."""
        if self._limit <= 0 or self._environment == "development":
            return await call_next(request)
        # CORS preflights carry no credentials and must never be throttled.
        if request.method == "OPTIONS":
            return await call_next(request)

        client_ip = request.client.host if request.client else "unknown"
        now = time.monotonic()
        window_start = now - _WINDOW_SECONDS
        if now - self._last_sweep >= _SWEEP_INTERVAL_SECONDS:
            self._sweep(window_start)
            self._last_sweep = now

        hits = self._hits.get(client_ip)
        if hits is None:
            hits = self._hits[client_ip] = deque()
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
                headers={"Retry-After": str(int(_WINDOW_SECONDS))},
            )

        hits.append(now)
        return await call_next(request)
