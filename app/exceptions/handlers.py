"""Register global exception handlers on the FastAPI application."""

import logging
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.exceptions.domain import AppError

logger = logging.getLogger(__name__)


def _detail_response(status_code: int, body: dict[str, Any]) -> JSONResponse:
    """Build the CF-284 standard JSON error response."""
    return JSONResponse(status_code=status_code, content=jsonable_encoder(body))


def _app_error_body(exc: AppError) -> dict[str, Any]:
    """Shape domain errors for clients."""
    error: dict[str, Any] = {"code": exc.code, "details": exc.fields}
    return {
        "success": False,
        "message": exc.message,
        "error": error,
        "detail": exc.message,
    }


def register_exception_handlers(app: FastAPI) -> None:
    """Attach exception handlers for domain, validation, and server errors."""

    @app.exception_handler(AppError)
    async def handle_app_error(_request: Request, exc: AppError) -> JSONResponse:
        return _detail_response(exc.status_code, _app_error_body(exc))

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        _request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        errors = exc.errors()
        return _detail_response(
            422,
            {
                "success": False,
                "message": "Validation failed.",
                "error": {
                    "code": "VALIDATION_ERROR",
                    "details": errors,
                },
                "detail": errors,
            },
        )

    @app.exception_handler(HTTPException)
    async def handle_http_exception(_request: Request, exc: HTTPException) -> JSONResponse:
        detail = exc.detail
        message = detail if isinstance(detail, str) else "Request failed."
        code = "HTTP_ERROR"
        if exc.status_code == 401:
            code = "UNAUTHORIZED"
        elif exc.status_code == 403:
            code = "FORBIDDEN"
        elif exc.status_code == 404:
            code = "NOT_FOUND"
        elif exc.status_code == 429:
            code = "RATE_LIMIT_EXCEEDED"
        return _detail_response(
            exc.status_code,
            {
                "success": False,
                "message": message,
                "error": {"code": code, "details": None if isinstance(detail, str) else detail},
                "detail": detail,
            },
        )

    @app.exception_handler(StarletteHTTPException)
    async def handle_starlette_http_exception(
        _request: Request, exc: StarletteHTTPException
    ) -> JSONResponse:
        detail = exc.detail
        message = detail if isinstance(detail, str) else "Request failed."
        return _detail_response(
            exc.status_code,
            {
                "success": False,
                "message": message,
                "error": {"code": "HTTP_ERROR", "details": None},
                "detail": detail,
            },
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_error(_request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled server error: %s", exc)
        return _detail_response(
            500,
            {
                "success": False,
                "message": "Internal server error.",
                "error": {"code": "INTERNAL_SERVER_ERROR", "details": None},
                "detail": "Internal server error.",
            },
        )