"""Object storage verification routes for operators and integration tests."""

from typing import Annotated

from fastapi import APIRouter, Depends, File, Path, UploadFile
from fastapi.responses import Response

from app.core.openapi import INFRA_ERROR_RESPONSES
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
    operation_id="uploadStorageObject",
    summary="Upload a file to object storage",
    description=(
        "Uploads a multipart file to the configured S3 bucket (PDF exports and assets). "
        "Empty files are rejected with 422. Requires the `X-Infrastructure-Api-Key` header when "
        "`INFRASTRUCTURE_API_KEY` is set (mandatory in production)."
    ),
    responses={
        201: {"description": "File stored successfully."},
        **INFRA_ERROR_RESPONSES,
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
    operation_id="downloadStorageObject",
    summary="Download a file from object storage",
    description=(
        "Streams object bytes from S3 by key. Keys must match the pattern used by exports "
        "(for example `exports/{uuid}/report.pdf`). Returns 404 when the object does not exist."
    ),
    responses={
        200: {"description": "Object bytes.", "content": {"application/octet-stream": {}}},
        **{k: INFRA_ERROR_RESPONSES[k] for k in (401, 403, 404, 502, 503, 500)},
    },
)
def download_storage_object(
    object_key: Annotated[
        str,
        Path(
            description="S3 object key (may include slashes).",
            example="exports/550e8400-e29b-41d4-a716-446655440000/report.pdf",
        ),
    ],
    _operator: Annotated[None, Depends(require_infrastructure_operator)],
    storage: StorageService = Depends(get_storage_service),
) -> Response:
    """Stream object bytes from S3."""
    data = storage.download_bytes(object_key)
    return Response(content=data, media_type="application/octet-stream")


@router.post(
    "/verification",
    response_model=StorageVerificationSuccessResponse,
    operation_id="verifyStorageRoundtrip",
    summary="Verify S3 upload and download round-trip",
    description=(
        "Uploads an internal verification payload and reads it back through the same storage "
        "service used by PDF export features. Intended for operators and CI—not for end users."
    ),
    responses={
        200: {"description": "Round-trip verification succeeded."},
        **{k: INFRA_ERROR_RESPONSES[k] for k in (401, 403, 502, 503, 500)},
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
