"""OpenAPI schema models for the CF-284 ``{detail: ...}`` error envelope."""

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class HttpDetailStringResponse(BaseModel):
    """Error response with a string ``detail`` message (401, 403, 404, 409, 500)."""

    model_config = ConfigDict(
        json_schema_extra={"example": {"detail": "Authentication required."}},
    )

    detail: str = Field(..., description="Human-readable error message for clients.")


class HttpDetailAppErrorFields(BaseModel):
    """Structured ``detail`` payload for domain validation errors."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "message": "Uploaded file is empty.",
                "code": "VALIDATION_ERROR",
                "fields": {"field": "file"},
            }
        }
    )

    message: str = Field(..., description="UI-safe error message.")
    code: str = Field(
        ...,
        description="Stable machine-readable error code.",
        examples=["VALIDATION_ERROR", "DATABASE_UNAVAILABLE", "NOT_FOUND"],
    )
    fields: dict[str, Any] | list[Any] | None = Field(
        default=None,
        description="Optional field-level validation metadata.",
    )


class HttpDetailAppErrorResponse(BaseModel):
    """Error response with structured AppError detail."""

    detail: HttpDetailAppErrorFields


class HttpDetailValidationResponse(BaseModel):
    """422 validation error list matching FastAPI RequestValidationError."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "detail": [
                    {
                        "type": "value_error",
                        "loc": ["body", "email"],
                        "msg": "value is not a valid email address",
                        "input": "not-an-email",
                    }
                ]
            }
        }
    )

    detail: list[dict[str, Any]] = Field(
        ...,
        description="Pydantic validation error objects (loc, msg, type, input).",
    )