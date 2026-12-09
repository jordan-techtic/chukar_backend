"""Register global exception handlers on the FastAPI application."""

import logging

from fastapi import FastAPI, HTTPException, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.exceptions.domain import AppError

logger = logging.getLogger(__name__)


def _detail_response(status_code: int, detail: object) -> JSONResponse:
    """Build the CF-284 standard {\"detail\": ...} error envelope."""
    return JSONResponse(status_code=status_code, content={"detail": jsonable_encoder(detail)})


def register_exception_handlers(app: FastAPI) -> None:
    """Attach exception handlers for domain, validation, and server errors."""

    @app.exception_handler(AppError)
    async def handle_app_error(_request: Request, exc: AppError) -> JSONResponse:
        if exc.details is not None:
            return _detail_response(
                exc.status_code,
                {"message": exc.message, "code": exc.code, "fields": exc.details},
            )
        return _detail_response(exc.status_code, exc.message)

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(_request: Request, exc: RequestValidationError) -> JSONResponse:
        return _detail_response(status_code=422, detail=exc.errors())

    @app.exception_handler(HTTPException)
    async def handle_http_exception(_request: Request, exc: HTTPException) -> JSONResponse:
        return _detail_response(exc.status_code, exc.detail)

    @app.exception_handler(StarletteHTTPException)
    async def handle_starlette_http_exception(
        _request: Request,
        exc: StarletteHTTPException,
    ) -> JSONResponse:
        return _detail_response(exc.status_code, exc.detail)

    @app.exception_handler(Exception)
    async def handle_unexpected_error(_request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled server error")
        return _detail_response(status_code=500, detail="Internal server error.")