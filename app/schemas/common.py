"""Shared API response schemas."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ApiSuccessResponse[T](BaseModel):
    """Standard success envelope."""

    model_config = ConfigDict(
        json_schema_extra={"examples": [{"success": True, "message": "OK", "data": {}}]},
    )

    success: Literal[True] = True
    message: str = Field(..., description="Human-readable success message for the UI.")
    data: T | None = Field(default=None, description="Optional response payload.")


class ErrorBody(BaseModel):
    """Machine-readable error payload for clients."""

    code: str = Field(
        ...,
        description="Stable error code for UI and clients.",
        examples=["VALIDATION_ERROR"],
    )
    details: object | None = Field(
        default=None,
        description="Optional structured details, e.g. field validation errors.",
    )


class ApiErrorResponse(BaseModel):
    """Documented error envelope (runtime handlers also set `detail` for CF-284)."""

    success: Literal[False] = False
    message: str = Field(..., description="Human-readable, UI-safe message.")
    error: ErrorBody
    detail: object = Field(..., description="FastAPI-compatible detail field.")