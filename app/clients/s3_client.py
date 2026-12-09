"""AWS S3 client wrapper — isolates boto3 from application services."""

from typing import Any

import boto3
from botocore.client import BaseClient
from botocore.exceptions import BotoCoreError, ClientError

from app.core.config import Settings
from app.core.logging import get_logger
from app.exceptions.domain import StorageNotFoundError, StorageOperationError

logger = get_logger(__name__)


class S3Client:
    """Low-level S3 operations using boto3."""

    def __init__(self, settings: Settings, client: BaseClient | None = None) -> None:
        """
        Initialize the S3 client.

        Args:
            settings: Application settings with bucket and credential configuration.
            client: Optional boto3 client for testing.
        """
        self._settings = settings
        self._bucket = settings.s3_bucket_name or ""
        self._client = client or self._build_client(settings)

    @staticmethod
    def _build_client(settings: Settings) -> BaseClient:
        """Create a boto3 S3 client from settings."""
        session_kwargs: dict[str, Any] = {"region_name": settings.aws_region}
        if settings.aws_access_key_id and settings.aws_secret_access_key:
            session_kwargs["aws_access_key_id"] = settings.aws_access_key_id
            session_kwargs["aws_secret_access_key"] = settings.aws_secret_access_key
        session = boto3.session.Session(**session_kwargs)
        client_kwargs: dict[str, Any] = {}
        if settings.s3_endpoint_url:
            client_kwargs["endpoint_url"] = settings.s3_endpoint_url
        return session.client("s3", **client_kwargs)

    @property
    def bucket_name(self) -> str:
        """Return the configured bucket name."""
        return self._bucket

    def put_object(self, key: str, body: bytes, content_type: str) -> None:
        """
        Upload an object to S3.

        Args:
            key: Object key within the bucket.
            body: Raw object bytes.
            content_type: MIME type for the object.
        """
        try:
            self._client.put_object(
                Bucket=self._bucket,
                Key=key,
                Body=body,
                ContentType=content_type,
            )
            logger.info("Uploaded object to S3 bucket=%s key=%s", self._bucket, key)
        except (ClientError, BotoCoreError) as exc:
            logger.exception("S3 upload failed for key %s", key)
            raise StorageOperationError(
                message="Failed to upload file to object storage.",
                code="STORAGE_UPLOAD_FAILED",
                details={"key": key},
            ) from exc

    def get_object_bytes(self, key: str) -> bytes:
        """
        Download an object from S3.

        Args:
            key: Object key within the bucket.

        Returns:
            Object body as bytes.
        """
        try:
            response = self._client.get_object(Bucket=self._bucket, Key=key)
            return response["Body"].read()
        except ClientError as exc:
            error_code = exc.response.get("Error", {}).get("Code", "")
            if error_code in ("NoSuchKey", "404", "NotFound"):
                raise StorageNotFoundError(message="The requested file was not found in storage.") from exc
            logger.exception("S3 download failed for key %s", key)
            raise StorageOperationError(
                message="Failed to download file from object storage.",
                code="STORAGE_DOWNLOAD_FAILED",
                details={"key": key},
            ) from exc
        except BotoCoreError as exc:
            logger.exception("S3 download failed for key %s", key)
            raise StorageOperationError(
                message="Failed to download file from object storage.",
                code="STORAGE_DOWNLOAD_FAILED",
                details={"key": key},
            ) from exc

    def head_object(self, key: str) -> bool:
        """
        Check whether an object exists.

        Args:
            key: Object key within the bucket.

        Returns:
            True if the object exists.
        """
        try:
            self._client.head_object(Bucket=self._bucket, Key=key)
            return True
        except ClientError as exc:
            error_code = exc.response.get("Error", {}).get("Code", "")
            if error_code in ("404", "NotFound", "NoSuchKey"):
                return False
            raise StorageOperationError(
                message="Failed to check object in storage.",
                code="STORAGE_HEAD_FAILED",
                details={"key": key},
            ) from exc