"""Expose the current request id to log records via ``request_id_ctx`` (CF-286).

Pure ASGI middleware that must run *inside* ``RequestLoggingMiddleware`` (add it to the
app before that middleware). It copies ``scope["state"]["request_id"]`` (set by the
request logging middleware after validating/minting the id) into the context var read
by ``JsonLogFormatter``, so every log line emitted while handling the request carries
``request_id``.
"""

from starlette.types import ASGIApp, Receive, Scope, Send

from app.core.logging import request_id_ctx


class RequestContextMiddleware:
    """Bind the request id to ``request_id_ctx`` for the duration of the request."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        request_id = (scope.get("state") or {}).get("request_id")
        token = request_id_ctx.set(request_id) if request_id else None
        try:
            await self.app(scope, receive, send)
        finally:
            if token is not None:
                request_id_ctx.reset(token)
