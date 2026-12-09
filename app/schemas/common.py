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
    error: Literal[None] = Field(
        default=None,
        description="Always null on success; populated on errors via ApiErrorResponse.",
    )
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

    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "success": False,
                    "message": "Validation failed.",
                    "error": {"code": "VALIDATION_ERROR", "details": []},
                    "detail": [],
                },
                {
                    "success": False,
                    "message": "Missing or invalid authorization header.",
                    "error": {"code": "UNAUTHORIZED", "details": None},
                    "detail": "Missing or invalid authorization header.",
                },
                {
                    "success": False,
                    "message": "Forbidden for this role.",
                    "error": {"code": "FORBIDDEN", "details": None},
                    "detail": "Forbidden for this role.",
                },
                {
                    "success": False,
                    "message": "An activity with this name already exists.",
                    "error": {
                        "code": "ACTIVITY_NAME_EXISTS",
                        "details": None,
                    },
                    "detail": "An activity with this name already exists.",
                },
            ]
        }
    )

    success: Literal[False] = False
    message: str = Field(..., description="Human-readable, UI-safe message.")
    error: ErrorBody
    detail: object = Field(..., description="FastAPI-compatible detail field.")
