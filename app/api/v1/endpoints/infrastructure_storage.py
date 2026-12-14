"""Object storage routes (CF-287): upload/download exports and assets, operator verification.

All routes require authentication (see app.dependencies.infrastructure_auth). Uploads are
size-limited (STORAGE_MAX_UPLOAD_BYTES, enforced while the body is received) and restricted
to STORAGE_ALLOWED_CONTENT_TYPES. Downloads are streamed as attachments.
"""

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Path, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import StreamingResponse
from starlette.datastructures import UploadFile
from starlette.formparsers import MultiPartException
from starlette.types import Message

from app.dependencies.infrastructure_auth import (
    require_infrastructure_operator,
    require_storage_access,
)
from app.dependencies.storage import get_storage_service
from app.exceptions.infrastructure import StoragePayloadTooLargeError, StorageValidationError
from app.schemas.common import ApiErrorResponse
from app.schemas.storage import (
    StorageObjectUploadResponseData,
    StorageUploadSuccessResponse,
    StorageVerificationResponseData,
    StorageVerificationSuccessResponse,
)
from app.services.storage_service import StorageService

router = APIRouter(prefix="/infrastructure/storage", tags=["Infrastructure - Object Storage"])

# Allowance for multipart boundaries/part headers on top of the file size limit.
_MULTIPART_OVERHEAD_BYTES = 64 * 1024

_ERRORS: dict[int | str, dict[str, Any]] = {
    401: {"model": ApiErrorResponse, "description": "Missing or invalid credentials."},
    403: {"model": ApiErrorResponse, "description": "Authenticated but not permitted."},
    502: {"model": ApiErrorResponse, "description": "Object storage backend error."},
    503: {"model": ApiErrorResponse, "description": "Object storage not configured."},
}


async def _receive_form_with_limit(request: Request, max_body_bytes: int):
    """Parse multipart form data, aborting as soon as the body exceeds ``max_body_bytes``."""
    declared = request.headers.get("content-length")
    if declared is not None and declared.isdigit() and int(declared) > max_body_bytes:
        raise StoragePayloadTooLargeError(max_body_bytes - _MULTIPART_OVERHEAD_BYTES)

    received = 0

    async def limited_receive() -> Message:
        nonlocal received
        message = await request.receive()
        if message["type"] == "http.request":
            received += len(message.get("body", b""))
            if received > max_body_bytes:
                raise StoragePayloadTooLargeError(max_body_bytes - _MULTIPART_OVERHEAD_BYTES)
        return message

    limited = Request(request.scope, limited_receive)
    try:
        return await limited.form(max_files=1, max_fields=5)
    except MultiPartException as exc:
        raise StorageValidationError(
            f"Invalid multipart body: {exc.message}", fields={"file": "invalid multipart"}
        ) from exc


@router.post(
    "/objects",
    response_model=StorageUploadSuccessResponse,
    status_code=201,
    operation_id="uploadStorageObject",
    summary="Upload a file to object storage",
    description=(
        "Multipart upload (field `file`) to the configured S3 bucket under `uploads/`. "
        "Requires `X-Infrastructure-Api-Key` or a Marketing Team Member bearer token. "
        "Rejects empty files/disallowed types (422) and files over STORAGE_MAX_UPLOAD_BYTES "
        "(413, default 25 MB)."
    ),
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                "multipart/form-data": {
                    "schema": {
                        "type": "object",
                        "required": ["file"],
                        "properties": {"file": {"type": "string", "format": "binary"}},
                    }
                }
            },
        }
    },
    responses={
        **_ERRORS,
        413: {"model": ApiErrorResponse, "description": "File too large."},
        422: {"model": ApiErrorResponse, "description": "Empty file or type not allowed."},
    },
)
async def upload_storage_object(
    request: Request,
    _auth: Annotated[None, Depends(require_storage_access)],
    storage: Annotated[StorageService, Depends(get_storage_service)],
) -> StorageUploadSuccessResponse:
    """Stream a multipart upload to S3 (auth is checked before the body is read)."""
    form = await _receive_form_with_limit(
        request, storage.max_upload_bytes + _MULTIPART_OVERHEAD_BYTES
    )
    try:
        upload = form.get("file")
        if not isinstance(upload, UploadFile):
            raise StorageValidationError("A file is required.", fields={"file": "required"})
        result = await run_in_threadpool(
            storage.upload_fileobj,
            upload.file,
            filename=upload.filename,
            content_type=upload.content_type,
        )
    finally:
        await form.close()
    return StorageUploadSuccessResponse(data=StorageObjectUploadResponseData(**result))


@router.get(
    "/objects/{object_key:path}",
    operation_id="downloadStorageObject",
    summary="Download a file from object storage",
    description=(
        "Streams object bytes as an attachment. Keys must be under `uploads/` or `exports/`. "
        "Requires `X-Infrastructure-Api-Key` or a Marketing Team Member bearer token."
    ),
    responses={
        200: {"description": "Object bytes.", "content": {"application/octet-stream": {}}},
        404: {"model": ApiErrorResponse, "description": "Object not found."},
        422: {"model": ApiErrorResponse, "description": "Invalid key."},
        **_ERRORS,
    },
)
def download_storage_object(
    object_key: Annotated[str, Path(description="Object key, e.g. uploads/<uuid>/report.pdf")],
    _auth: Annotated[None, Depends(require_storage_access)],
    storage: Annotated[StorageService, Depends(get_storage_service)],
) -> StreamingResponse:
    """Stream an object from S3."""
    chunks, length = storage.open_download(object_key)
    filename = object_key.rsplit("/", 1)[-1]
    headers = {
        "Content-Disposition": f'attachment; filename="{filename}"',
        "X-Content-Type-Options": "nosniff",
        "Cache-Control": "private, no-store",
    }
    if length is not None:
        headers["Content-Length"] = str(length)
    return StreamingResponse(chunks, media_type="application/octet-stream", headers=headers)


@router.post(
    "/verification",
    response_model=StorageVerificationSuccessResponse,
    operation_id="verifyStorageRoundtrip",
    summary="Verify S3 write/read/delete round-trip (operators only)",
    description=(
        "Writes a probe object under `healthchecks/`, reads it back and deletes it. "
        "Requires `X-Infrastructure-Api-Key`."
    ),
    responses=_ERRORS,
)
def verify_storage_roundtrip(
    _operator: Annotated[None, Depends(require_infrastructure_operator)],
    storage: Annotated[StorageService, Depends(get_storage_service)],
) -> StorageVerificationSuccessResponse:
    """Run the storage verification probe."""
    return StorageVerificationSuccessResponse(
        data=StorageVerificationResponseData(**storage.verify_roundtrip())
    )
