"""Pydantic schemas for the object storage API."""

from pydantic import BaseModel, ConfigDict, Field


class StorageObjectUploadResponseData(BaseModel):
    """Uploaded object metadata."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "key": "uploads/550e8400-e29b-41d4-a716-446655440000/report.pdf",
                "bucket": "chukar-app-assets",
                "content_type": "application/pdf",
                "size_bytes": 10240,
            }
        }
    )

    key: str = Field(..., description="Object key within the configured bucket.")
    bucket: str = Field(..., description="S3 bucket name.")
    content_type: str = Field(..., description="MIME type stored with the object.")
    size_bytes: int = Field(..., description="Object size in bytes.")


class StorageUploadSuccessResponse(BaseModel):
    """Success envelope for storage upload."""

    success: bool = Field(default=True)
    message: str = Field(default="File uploaded successfully.")
    data: StorageObjectUploadResponseData


class StorageVerificationResponseData(BaseModel):
    """Result of a write/read/delete verification probe."""

    key: str = Field(..., description="Temporary probe object key (deleted after the check).")
    verified: bool = Field(..., description="True when the round-trip byte comparison passed.")
    byte_length: int = Field(..., description="Size of the probe payload in bytes.")


class StorageVerificationSuccessResponse(BaseModel):
    """Success envelope for storage verification."""

    success: bool = Field(default=True)
    message: str = Field(default="Object storage verification succeeded.")
    data: StorageVerificationResponseData
