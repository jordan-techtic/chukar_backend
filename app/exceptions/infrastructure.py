"""Errors raised by infrastructure integrations (object storage, secrets providers)."""

from app.exceptions.domain import AppError


class StorageConfigurationError(AppError):
    """503 — object storage is not configured (S3_BUCKET_NAME unset)."""

    def __init__(
        self,
        message: str = "Object storage is not configured.",
        *,
        code: str = "STORAGE_NOT_CONFIGURED",
    ) -> None:
        super().__init__(message, status_code=503, code=code)


class StorageOperationError(AppError):
    """502 — the object storage backend returned an error."""

    def __init__(
        self,
        message: str = "Object storage operation failed.",
        *,
        code: str = "STORAGE_OPERATION_FAILED",
    ) -> None:
        super().__init__(message, status_code=502, code=code)


class StorageNotFoundError(AppError):
    """404 — the requested object does not exist."""

    def __init__(
        self,
        message: str = "The requested file was not found in storage.",
        *,
        code: str = "STORAGE_OBJECT_NOT_FOUND",
    ) -> None:
        super().__init__(message, status_code=404, code=code)


class StorageValidationError(AppError):
    """422 — invalid key, empty file, or disallowed content type."""

    def __init__(
        self,
        message: str,
        *,
        code: str = "VALIDATION_ERROR",
        fields: dict[str, str] | None = None,
    ) -> None:
        super().__init__(message, status_code=422, code=code, fields=fields)


class StoragePayloadTooLargeError(AppError):
    """413 — upload exceeds STORAGE_MAX_UPLOAD_BYTES."""

    def __init__(self, max_bytes: int) -> None:
        super().__init__(
            f"Uploaded file exceeds the maximum size of {max_bytes} bytes.",
            status_code=413,
            code="PAYLOAD_TOO_LARGE",
            fields={"file": f"max {max_bytes} bytes"},
        )


class SecretsConfigurationError(AppError):
    """Secrets provider selected but not configured (startup error, never an HTTP response)."""

    def __init__(self, message: str, *, code: str = "SECRETS_NOT_CONFIGURED") -> None:
        super().__init__(message, status_code=500, code=code)


class SecretsRetrievalError(AppError):
    """Secrets provider request failed or returned an unusable payload."""

    def __init__(self, message: str, *, code: str = "SECRETS_RETRIEVAL_FAILED") -> None:
        super().__init__(message, status_code=500, code=code)
