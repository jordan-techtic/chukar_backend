"""Shared OpenAPI metadata: security schemes and documented error responses."""

from typing import Any

from fastapi import FastAPI
from fastapi.openapi.utils import get_openapi

from app.schemas.openapi_errors import (
    HttpDetailAppErrorResponse,
    HttpDetailStringResponse,
    HttpDetailValidationResponse,
)


def _json_error(
    description: str,
    model: type,
    example: dict[str, Any],
) -> dict[str, Any]:
    """Build a documented error response entry for FastAPI route decorators."""
    return {
        "description": description,
        "model": model,
        "content": {"application/json": {"example": example}},
    }


COMMON_ERROR_RESPONSES: dict[int, dict[str, Any]] = {
    400: _json_error(
        "Business rule violation or bad request.",
        HttpDetailStringResponse,
        {"detail": "New and confirm passwords do not match."},
    ),
    401: _json_error(
        "Missing or invalid Bearer JWT.",
        HttpDetailStringResponse,
        {"detail": "Authentication required."},
    ),
    403: _json_error(
        "Authenticated user lacks the required role or permission.",
        HttpDetailStringResponse,
        {"detail": "You do not have permission to perform this action."},
    ),
    404: _json_error(
        "Requested resource was not found.",
        HttpDetailStringResponse,
        {"detail": "The requested resource was not found."},
    ),
    409: _json_error(
        "Conflict with existing data (duplicate name, email, etc.).",
        HttpDetailStringResponse,
        {"detail": "A record with this identifier already exists."},
    ),
    422: _json_error(
        "Request validation failed.",
        HttpDetailValidationResponse,
        {
            "detail": [
                {
                    "type": "string_too_short",
                    "loc": ["body", "first_name"],
                    "msg": "String should have at least 1 character",
                    "input": "",
                }
            ]
        },
    ),
    500: _json_error(
        "Unexpected server error.",
        HttpDetailStringResponse,
        {"detail": "Internal server error."},
    ),
    502: _json_error(
        "Upstream dependency failure (storage or secrets provider).",
        HttpDetailStringResponse,
        {"detail": "Failed to upload file to object storage."},
    ),
    503: _json_error(
        "Service unavailable (database or configuration).",
        HttpDetailStringResponse,
        {"detail": "Database connectivity check failed."},
    ),
}

INFRA_ERROR_RESPONSES: dict[int, dict[str, Any]] = {
    404: _json_error(
        "Object not found in S3.",
        HttpDetailStringResponse,
        {"detail": "The requested file was not found in storage."},
    ),
    401: _json_error(
        "Missing or invalid X-Infrastructure-Api-Key header.",
        HttpDetailStringResponse,
        {"detail": "Infrastructure API key required."},
    ),
    403: _json_error(
        "Infrastructure operator routes disabled without configured API key (production).",
        HttpDetailStringResponse,
        {
            "detail": "Infrastructure operator routes are disabled without INFRASTRUCTURE_API_KEY.",
        },
    ),
    422: _json_error(
        "Validation error (empty file or invalid input).",
        HttpDetailAppErrorResponse,
        {
            "detail": {
                "message": "Uploaded file is empty.",
                "code": "VALIDATION_ERROR",
                "fields": {"field": "file"},
            }
        },
    ),
    502: COMMON_ERROR_RESPONSES[502],
    503: _json_error(
        "Object storage is not configured.",
        HttpDetailStringResponse,
        {"detail": "S3_BUCKET_NAME is not set. Configure object storage before uploading files."},
    ),
    500: COMMON_ERROR_RESPONSES[500],
}

PUBLIC_ERROR_RESPONSES: dict[int, dict[str, Any]] = {
    500: COMMON_ERROR_RESPONSES[500],
    503: COMMON_ERROR_RESPONSES[503],
}


def configure_openapi_documentation(app: FastAPI) -> None:
    """Attach security schemes and default security requirements to generated OpenAPI."""

    def custom_openapi() -> dict[str, Any]:
        if app.openapi_schema:
            return app.openapi_schema
        schema = get_openapi(
            title=app.title,
            version=app.version,
            description=app.description,
            routes=app.routes,
        )
        components = schema.setdefault("components", {})
        schemes = components.setdefault("securitySchemes", {})
        schemes["BearerAuth"] = {
            "type": "http",
            "scheme": "bearer",
            "bearerFormat": "JWT",
            "description": "Marketing team member access token from login/auth service.",
        }
        schemes["InfrastructureApiKey"] = {
            "type": "apiKey",
            "in": "header",
            "name": "X-Infrastructure-Api-Key",
            "description": "Operator secret for S3 verification routes (INFRASTRUCTURE_API_KEY).",
        }
        for path, path_item in schema.get("paths", {}).items():
            for http_method, operation in path_item.items():
                if http_method not in {"get", "post", "put", "patch", "delete", "options"}:
                    continue
                if path.startswith("/api/v1/marketing-team-member"):
                    operation["security"] = [{"BearerAuth": []}]
                elif path.startswith("/api/v1/infrastructure/storage"):
                    operation["security"] = [{"InfrastructureApiKey": []}]
                elif path in {"/health", "/api/v1/health", "/metrics"}:
                    operation["security"] = []
        app.openapi_schema = schema
        return schema

    app.openapi = custom_openapi