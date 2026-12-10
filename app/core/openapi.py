"""Shared OpenAPI metadata: security schemes and documented error responses."""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI

COMMON_ERROR_RESPONSES: dict[int | str, dict[str, Any]] = {
    400: {
        "description": "Business rule violation or bad request.",
        "content": {
            "application/json": {
                "example": {
                    "detail": {
                        "message": "Email subject or audience notes must be at most 255 characters.",
                        "code": "EMAIL_SUBJECT_TOO_LONG",
                    }
                }
            }
        },
    },
    401: {
        "description": "Missing or invalid Bearer JWT.",
        "content": {
            "application/json": {
                "example": {"detail": {"message": "Authentication required.", "code": "UNAUTHORIZED"}}
            }
        },
    },
    403: {
        "description": "Authenticated user lacks the required role or permission.",
        "content": {
            "application/json": {
                "example": {
                    "detail": {
                        "message": "You do not have permission to perform this action.",
                        "code": "FORBIDDEN",
                    }
                }
            }
        },
    },
    409: {
        "description": "Conflict with existing data (duplicate name, email, etc.).",
        "content": {
            "application/json": {
                "example": {
                    "detail": {
                        "message": "An activity type with this name already exists.",
                        "code": "ACTIVITY_TYPE_NAME_ALREADY_EXISTS",
                    }
                }
            }
        },
    },
    422: {
        "description": "Request validation failed.",
        "content": {
            "application/json": {
                "example": {
                    "detail": [
                        {
                            "type": "string_too_short",
                            "loc": ["body", "activity_name"],
                            "msg": "String should have at least 1 character",
                        }
                    ]
                }
            }
        },
    },
    500: {
        "description": "Unexpected server error.",
        "content": {
            "application/json": {
                "example": {
                    "detail": {"message": "Internal server error.", "code": "INTERNAL_SERVER_ERROR"}
                }
            }
        },
    },
}


def attach_openapi_metadata(app: FastAPI) -> None:
    """Attach security schemes and default security requirements to generated OpenAPI."""
    if not app.openapi_schema:
        app.openapi()

    schema = app.openapi_schema
    schema.setdefault("components", {})
    schema["components"].setdefault("securitySchemes", {})
    schema["components"]["securitySchemes"]["BearerAuth"] = {
        "type": "http",
        "scheme": "bearer",
        "bearerFormat": "JWT",
        "description": "Marketing team member access token from login/auth service.",
    }