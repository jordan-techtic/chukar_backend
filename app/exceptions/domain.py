"""Domain-level errors raised from services."""


class AppError(Exception):
    """Base application error with HTTP mapping metadata."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int = 400,
        code: str = "APPLICATION_ERROR",
        fields: dict[str, str] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.code = code
        self.fields = fields


class BadRequestError(AppError):
    """400 — client supplied invalid business input."""

    def __init__(
        self,
        message: str,
        *,
        code: str = "BAD_REQUEST",
        fields: dict[str, str] | None = None,
    ) -> None:
        super().__init__(message, status_code=400, code=code, fields=fields)


class UnauthorizedError(AppError):
    """401 — missing or invalid credentials."""

    def __init__(self, message: str = "Unauthenticated.", *, code: str = "UNAUTHORIZED") -> None:
        super().__init__(message, status_code=401, code=code)


class ForbiddenError(AppError):
    """403 — authenticated but not permitted."""

    def __init__(self, message: str = "Forbidden.", *, code: str = "FORBIDDEN") -> None:
        super().__init__(message, status_code=403, code=code)


class NotFoundError(AppError):
    """404 — resource not found."""

    def __init__(self, message: str = "Not found.", *, code: str = "NOT_FOUND") -> None:
        super().__init__(message, status_code=404, code=code)


class ConflictError(AppError):
    """409 — state conflict such as duplicate unique field."""

    def __init__(self, message: str, *, code: str = "CONFLICT") -> None:
        super().__init__(message, status_code=409, code=code)