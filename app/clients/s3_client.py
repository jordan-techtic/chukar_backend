"""AWS S3 client wrapper — isolates boto3 from application services (CF-287).

Credentials come from the default boto3 chain (IAM task/instance role in AWS, AWS_* env
vars or a profile locally). No static keys are read from Settings.
"""

from collections.abc import Iterator
from functools import lru_cache
from typing import IO, Any

import boto3
from botocore.client import BaseClient
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

from app.core.config import Settings
from app.core.logging import get_logger
from app.exceptions.infrastructure import StorageNotFoundError, StorageOperationError

logger = get_logger(__name__)

_NOT_FOUND_CODES = frozenset({"NoSuchKey", "404", "NotFound"})
_BOTO_CONFIG = Config(connect_timeout=5, read_timeout=30, retries={"max_attempts": 3})
_STREAM_CHUNK_BYTES = 64 * 1024


@lru_cache(maxsize=8)
def _boto_s3_client(region_name: str, endpoint_url: str | None) -> BaseClient:
    """boto3 clients are thread-safe and expensive to build; reuse per (region, endpoint)."""
    return boto3.client(
        "s3", region_name=region_name, endpoint_url=endpoint_url or None, config=_BOTO_CONFIG
    )


def _error_code(exc: ClientError) -> str:
    return str(exc.response.get("Error", {}).get("Code", ""))


class S3Client:
    """Low-level S3 operations on the configured bucket."""

    def __init__(self, settings: Settings, client: BaseClient | None = None) -> None:
        self._bucket = (settings.s3_bucket_name or "").strip()
        self._client = client or _boto_s3_client(settings.aws_region, settings.s3_endpoint_url)

    @property
    def bucket_name(self) -> str:
        """Configured bucket name."""
        return self._bucket

    def upload_fileobj(self, key: str, fileobj: IO[bytes], content_type: str) -> None:
        """Stream a file-like object to S3 (multipart for large bodies)."""
        try:
            self._client.upload_fileobj(
                fileobj, self._bucket, key, ExtraArgs={"ContentType": content_type}
            )
        except (ClientError, BotoCoreError) as exc:
            logger.exception("S3 upload failed bucket=%s key=%s", self._bucket, key)
            raise StorageOperationError(
                "Failed to upload file to object storage.", code="STORAGE_UPLOAD_FAILED"
            ) from exc
        logger.info("Uploaded object bucket=%s key=%s", self._bucket, key)

    def open_object(self, key: str) -> tuple[Iterator[bytes], int | None, str | None]:
        """Open an object for streaming.

        Returns:
            (chunk iterator, content length, stored content type).
        """
        try:
            response: dict[str, Any] = self._client.get_object(Bucket=self._bucket, Key=key)
        except ClientError as exc:
            if _error_code(exc) in _NOT_FOUND_CODES:
                raise StorageNotFoundError() from exc
            logger.exception("S3 download failed bucket=%s key=%s", self._bucket, key)
            raise StorageOperationError(
                "Failed to download file from object storage.", code="STORAGE_DOWNLOAD_FAILED"
            ) from exc
        except BotoCoreError as exc:
            logger.exception("S3 download failed bucket=%s key=%s", self._bucket, key)
            raise StorageOperationError(
                "Failed to download file from object storage.", code="STORAGE_DOWNLOAD_FAILED"
            ) from exc
        body = response["Body"]
        return (
            body.iter_chunks(chunk_size=_STREAM_CHUNK_BYTES),
            response.get("ContentLength"),
            response.get("ContentType"),
        )

    def get_object_bytes(self, key: str) -> bytes:
        """Download a (small) object fully into memory."""
        chunks, _, _ = self.open_object(key)
        return b"".join(chunks)

    def object_exists(self, key: str) -> bool:
        """True when the object exists."""
        try:
            self._client.head_object(Bucket=self._bucket, Key=key)
        except ClientError as exc:
            if _error_code(exc) in _NOT_FOUND_CODES:
                return False
            raise StorageOperationError(
                "Failed to check object in storage.", code="STORAGE_HEAD_FAILED"
            ) from exc
        except BotoCoreError as exc:
            raise StorageOperationError(
                "Failed to check object in storage.", code="STORAGE_HEAD_FAILED"
            ) from exc
        return True

    def delete_object(self, key: str) -> None:
        """Delete an object (no error if it does not exist)."""
        try:
            self._client.delete_object(Bucket=self._bucket, Key=key)
        except (ClientError, BotoCoreError) as exc:
            raise StorageOperationError(
                "Failed to delete object from storage.", code="STORAGE_DELETE_FAILED"
            ) from exc
