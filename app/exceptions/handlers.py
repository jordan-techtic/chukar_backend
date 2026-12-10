"""Register global exception handlers on the FastAPI application."""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.exceptions.domain import AppError


def build_error_envelope(
    message: str,
    *,
    code: str,
    details: Any = None,
) -> dict[str, Any]:
    """Build the CF-284 standard ``{\"detail\": ...}`` error envelope."""
    payload: dict[str, Any] = {"message": message, "code": code}
    if details is not None:
        payload["details"] = details
    return {"detail": payload}


def register_exception_handlers(app: FastAPI) -> None:
    """Attach exception handlers for domain, validation, and server errors."""

    @app.exception_handler(AppError)
    async def app_error_handler(_request: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=build_error_envelope(
                exc.message,
                code=exc.code,
                details=exc.details,
            ),
        )

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(
        _request: Request,
        exc: RequestValidationError,
    ) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content={"detail": jsonable_encoder(exc.errors())},
        )

    @app.exception_handler(Exception)
    async def unhandled_error_handler(_request: Request, _exc: Exception) -> JSONResponse:
        return JSONResponse(
            status_code=500,
            content=build_error_envelope(
                "Internal server error.",
                code="INTERNAL_SERVER_ERROR",
            ),
        )