"""Domain-level application exceptions."""


class AppError(Exception):
    """Base application error with HTTP mapping metadata."""

    def __init__(
        self,
        message: str,
        code: str,
        status_code: int = 400,
        details: dict | list | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.status_code = status_code
        self.details = details


class BadRequestError(AppError):
    """Raised for business rule violations that are not validation errors."""

    def __init__(self, message: str, code: str = "BAD_REQUEST", details: dict | None = None) -> None:
        super().__init__(message=message, code=code, status_code=400, details=details)


class UnauthorizedError(AppError):
    """Raised for missing or invalid credentials."""

    def __init__(self, message: str = "Authentication required.") -> None:
        super().__init__(message=message, code="UNAUTHORIZED", status_code=401, details=None)


class ForbiddenError(AppError):
    """Raised when the user lacks permission."""

    def __init__(self, message: str = "Forbidden.") -> None:
        super().__init__(message=message, code="FORBIDDEN", status_code=403, details=None)


class NotFoundError(AppError):
    """Raised when a resource is not found."""

    def __init__(self, message: str = "Resource not found.") -> None:
        super().__init__(message=message, code="NOT_FOUND", status_code=404, details=None)


class ConflictError(AppError):
    """Raised on conflicting state such as duplicate records."""

    def __init__(self, message: str = "Resource conflict.", code: str = "CONFLICT") -> None:
        super().__init__(message=message, code=code, status_code=409, details=None)


class StorageConfigurationError(AppError):
    """Raised when object storage is not configured."""

    def __init__(self, message: str = "Object storage is not configured.") -> None:
        super().__init__(
            message=message,
            code="STORAGE_NOT_CONFIGURED",
            status_code=503,
            details=None,
        )


class StorageNotFoundError(AppError):
    """Raised when an object key does not exist in storage."""

    def __init__(self, message: str = "Object not found in storage.") -> None:
        super().__init__(
            message=message,
            code="STORAGE_OBJECT_NOT_FOUND",
            status_code=404,
            details=None,
        )


class StorageOperationError(AppError):
    """Raised when upload or download fails."""

    def __init__(self, message: str, code: str, details: dict | None = None) -> None:
        super().__init__(message=message, code=code, status_code=502, details=details)


class SecretsConfigurationError(AppError):
    """Raised when secrets manager integration is misconfigured."""

    def __init__(self, message: str, code: str = "SECRETS_NOT_CONFIGURED") -> None:
        super().__init__(message=message, code=code, status_code=503, details=None)


class SecretsRetrievalError(AppError):
    """Raised when secrets cannot be fetched from the provider."""

    def __init__(self, message: str, code: str = "SECRETS_RETRIEVAL_FAILED") -> None:
        super().__init__(message=message, code=code, status_code=502, details=None)