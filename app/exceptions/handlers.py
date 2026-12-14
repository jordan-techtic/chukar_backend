"""Register global exception handlers on the FastAPI application."""

import logging
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError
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


_SAFE_ERROR_KEYS = ("type", "loc", "msg")

# SQLSTATE classes (PostgreSQL) and SQLite message fragments for integrity errors.
_UNIQUE_SQLSTATE = "23505"
_UNIQUE_SQLITE_MARKERS = ("UNIQUE constraint failed",)


def sanitize_validation_errors(errors: Any) -> list[dict[str, Any]]:
    """Keep only ``type``/``loc``/``msg`` from pydantic errors.

    ``input`` and ``ctx`` echo client-submitted values (passwords, tokens) and
    internal objects back in responses/logs, so they are dropped.
    """
    cleaned: list[dict[str, Any]] = []
    for error in errors or []:
        if not isinstance(error, dict):
            cleaned.append({"type": "value_error", "loc": [], "msg": str(error)})
            continue
        item = {key: error[key] for key in _SAFE_ERROR_KEYS if key in error}
        if "loc" in item:
            item["loc"] = list(item["loc"])
        cleaned.append(item)
    return cleaned


def _validation_response(errors: Any) -> JSONResponse:
    details = sanitize_validation_errors(errors)
    return _detail_response(
        422,
        {
            "success": False,
            "message": "Validation failed.",
            "error": {
                "code": "VALIDATION_ERROR",
                "details": details,
            },
            "detail": details,
        },
    )


def is_unique_violation(exc: IntegrityError) -> bool:
    """True when an IntegrityError is a unique-constraint violation (any dialect)."""
    orig = getattr(exc, "orig", None)
    sqlstate = getattr(orig, "sqlstate", None) or getattr(orig, "pgcode", None)
    if sqlstate is not None:
        return str(sqlstate) == _UNIQUE_SQLSTATE
    text = str(orig if orig is not None else exc)
    return any(marker in text for marker in _UNIQUE_SQLITE_MARKERS)


def register_exception_handlers(app: FastAPI) -> None:
    """Attach exception handlers for domain, validation, and server errors."""

    @app.exception_handler(AppError)
    async def handle_app_error(_request: Request, exc: AppError) -> JSONResponse:
        return _detail_response(exc.status_code, _app_error_body(exc))

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        _request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        return _validation_response(exc.errors())

    @app.exception_handler(ValidationError)
    async def handle_pydantic_validation_error(
        _request: Request, exc: ValidationError
    ) -> JSONResponse:
        """pydantic errors raised inside endpoints/dependencies are client input errors."""
        return _validation_response(exc.errors(include_input=False, include_context=False))

    @app.exception_handler(IntegrityError)
    async def handle_integrity_error(request: Request, exc: IntegrityError) -> JSONResponse:
        """Map DB constraint races (e.g. two identical concurrent creates) to 4xx, not 500."""
        unique = is_unique_violation(exc)
        status_code = 409 if unique else 400
        code = "CONFLICT" if unique else "CONSTRAINT_VIOLATION"
        message = (
            "A record with the same unique value already exists."
            if unique
            else "The request violates a data integrity constraint."
        )
        logger.warning(
            "Integrity error on %s %s mapped to %s: %s",
            request.method,
            request.url.path,
            status_code,
            type(getattr(exc, "orig", exc)).__name__,
        )
        return _detail_response(
            status_code,
            {
                "success": False,
                "message": message,
                "error": {"code": code, "details": None},
                "detail": message,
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