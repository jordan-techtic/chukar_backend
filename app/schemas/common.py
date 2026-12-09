"""Shared API response schemas."""

from typing import Any, Generic, TypeVar

from pydantic import BaseModel, ConfigDict, Field

T = TypeVar("T")


class ErrorBody(BaseModel):
    """Machine-readable error payload for clients."""

    model_config = ConfigDict(json_schema_extra={"example": {"code": "VALIDATION_ERROR", "details": None}})

    code: str = Field(..., description="Stable error code for UI and clients.", examples=["VALIDATION_ERROR"])
    details: Any = Field(
        default=None,
        description="Optional structured details, e.g. field validation errors.",
    )


class ApiErrorResponse(BaseModel):
    """Standard error envelope."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "success": False,
                "message": "Validation failed.",
                "error": {"code": "VALIDATION_ERROR", "details": []},
            }
        }
    )

    success: bool = Field(default=False, description="Always false for errors.")
    message: str = Field(..., description="Human-readable, UI-safe message.")
    error: ErrorBody


class ApiSuccessResponse(BaseModel, Generic[T]):
    """Standard success envelope."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "success": True,
                "message": "Operation completed.",
                "data": {},
            }
        }
    )

    success: bool = Field(default=True, description="Always true on success.")
    message: str = Field(..., description="Human-readable success message.")
    data: T