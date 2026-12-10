"""Domain-level application exceptions."""

from __future__ import annotations

from typing import Any


class AppError(Exception):
    """Base application error with HTTP mapping metadata."""

    status_code: int = 400
    default_code: str = "APP_ERROR"

    def __init__(
        self,
        message: str,
        *,
        code: str | None = None,
        details: dict[str, Any] | list[Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.code = code or self.default_code
        self.details = details


class BadRequestError(AppError):
    """Raised for business rule violations that are not validation errors."""

    status_code = 400
    default_code = "BAD_REQUEST"


class UnauthorizedError(AppError):
    """Raised for missing or invalid credentials."""

    status_code = 401
    default_code = "UNAUTHORIZED"

    def __init__(self, message: str = "Authentication required.") -> None:
        super().__init__(message, code=self.default_code)


class ForbiddenError(AppError):
    """Raised when the user lacks permission."""

    status_code = 403
    default_code = "FORBIDDEN"

    def __init__(
        self,
        message: str = "You do not have permission to perform this action.",
    ) -> None:
        super().__init__(message, code=self.default_code)


class NotFoundError(AppError):
    """Raised when a resource is not found."""

    status_code = 404
    default_code = "NOT_FOUND"

    def __init__(self, message: str = "The requested resource was not found.") -> None:
        super().__init__(message, code=self.default_code)


class ConflictError(AppError):
    """Raised on conflicting state such as duplicate records."""

    status_code = 409
    default_code = "CONFLICT"