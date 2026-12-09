"""Object storage verification routes for operators and integration tests."""

from typing import Annotated

from fastapi import APIRouter, Depends, File, UploadFile
from fastapi.responses import Response

from app.dependencies.infrastructure_auth import require_infrastructure_operator
from app.dependencies.storage import get_storage_service
from app.schemas.storage import (
    StorageObjectUploadResponseData,
    StorageUploadSuccessResponse,
    StorageVerificationResponseData,
    StorageVerificationSuccessResponse,
)
from app.services.storage_service import StorageService

router = APIRouter(prefix="/infrastructure/storage", tags=["Infrastructure — Object Storage"])


@router.post(
    "/objects",
    response_model=StorageUploadSuccessResponse,
    status_code=201,
    summary="Upload a file to object storage",
    description=(
        "Uploads a file to the configured S3 bucket. Used to verify bucket permissions and "
        "application connectivity. Requires the ``X-Infrastructure-Api-Key`` header when "
        "``INFRASTRUCTURE_API_KEY`` is configured (mandatory in production)."
    ),
    responses={
        201: {"description": "File stored successfully."},
        401: {"description": "Missing or invalid infrastructure API key."},
        403: {"description": "Infrastructure API disabled in production without a key."},
        422: {"description": "Validation error (empty file or invalid input)."},
        502: {"description": "Upload to S3 failed.", "model": None},
        503: {"description": "Object storage is not configured.", "model": None},
    },
)
def upload_storage_object(
    _operator: Annotated[None, Depends(require_infrastructure_operator)],
    file: UploadFile = File(..., description="File bytes to upload to S3."),
    storage: StorageService = Depends(get_storage_service),
) -> StorageUploadSuccessResponse:
    """Upload a multipart file to S3."""
    raw = file.file.read()
    if not raw:
        from app.exceptions.domain import AppError

        raise AppError(
            message="Uploaded file is empty.",
            code="VALIDATION_ERROR",
            status_code=422,
            details={"field": "file"},
        )
    content_type = file.content_type or "application/octet-stream"
    key = storage.build_export_key(file.filename or "upload.bin")
    result = storage.upload_bytes(key, raw, content_type=content_type)
    return StorageUploadSuccessResponse(
        message="File uploaded successfully.",
        data=StorageObjectUploadResponseData(**result),
    )


@router.get(
    "/objects/{object_key:path}",
    summary="Download a file from object storage",
    description=(
        "Retrieves an object by key from the configured S3 bucket. Requires "
        "``X-Infrastructure-Api-Key`` when ``INFRASTRUCTURE_API_KEY`` is configured."
    ),
    responses={
        200: {"description": "Object bytes.", "content": {"application/octet-stream": {}}},
        401: {"description": "Missing or invalid infrastructure API key."},
        403: {"description": "Infrastructure API disabled in production without a key."},
        404: {"description": "Object not found."},
        502: {"description": "Download from S3 failed."},
        503: {"description": "Object storage is not configured."},
    },
)
def download_storage_object(
    object_key: str,
    _operator: Annotated[None, Depends(require_infrastructure_operator)],
    storage: StorageService = Depends(get_storage_service),
) -> Response:
    """Stream object bytes from S3."""
    data = storage.download_bytes(object_key)
    return Response(content=data, media_type="application/octet-stream")


@router.post(
    "/verification",
    response_model=StorageVerificationSuccessResponse,
    summary="Verify S3 upload and download round-trip",
    description=(
        "Uploads a small test payload and reads it back through the same storage service "
        "used by PDF export features. Requires ``X-Infrastructure-Api-Key`` when configured."
    ),
    responses={
        200: {"description": "Round-trip verification succeeded."},
        401: {"description": "Missing or invalid infrastructure API key."},
        403: {"description": "Infrastructure API disabled in production without a key."},
        502: {"description": "Storage operation or verification failed."},
        503: {"description": "Object storage is not configured."},
    },
)
def verify_storage_roundtrip(
    _operator: Annotated[None, Depends(require_infrastructure_operator)],
    storage: StorageService = Depends(get_storage_service),
) -> StorageVerificationSuccessResponse:
    """Run an internal round-trip verification against S3."""
    payload = b"chukar-storage-verification"
    result = storage.verify_roundtrip(payload)
    return StorageVerificationSuccessResponse(
        data=StorageVerificationResponseData(**result),
    )
