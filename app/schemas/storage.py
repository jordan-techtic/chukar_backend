"""Pydantic schemas for object storage API."""

from pydantic import BaseModel, ConfigDict, Field


class StorageObjectUploadResponseData(BaseModel):
    """Uploaded object metadata returned to clients."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "key": "exports/550e8400-e29b-41d4-a716-446655440000/report.pdf",
                "bucket": "my-app-bucket",
                "content_type": "application/pdf",
            }
        }
    )

    key: str = Field(..., description="Object key within the configured bucket.")
    bucket: str = Field(..., description="S3 bucket name (configuration only, not an AWS internal id).")
    content_type: str = Field(..., description="MIME type stored with the object.")


class StorageUploadSuccessResponse(BaseModel):
    """Success envelope for storage upload."""

    success: bool = Field(default=True)
    message: str = Field(default="File uploaded successfully.")
    data: StorageObjectUploadResponseData


class StorageVerificationResponseData(BaseModel):
    """Result of an upload-and-download verification check."""

    key: str = Field(..., description="Temporary test object key.")
    verified: bool = Field(..., description="True when round-trip byte comparison succeeded.")
    byte_length: int = Field(..., description="Size of the verified payload in bytes.")


class StorageVerificationSuccessResponse(BaseModel):
    """Success envelope for storage verification."""

    success: bool = Field(default=True)
    message: str = Field(default="Object storage verification succeeded.")
    data: StorageVerificationResponseData