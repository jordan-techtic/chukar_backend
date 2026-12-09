"""Object storage operations for PDF exports and other assets."""

import re
import uuid

from app.clients.s3_client import S3Client
from app.core.config import Settings
from app.exceptions.domain import AppError, StorageConfigurationError, StorageOperationError

_OBJECT_KEY_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._\-/]{0,1023}$")


class StorageService:
    """Application-facing storage API backed by S3."""

    def __init__(self, settings: Settings, s3_client: S3Client | None = None) -> None:
        """
        Initialize the storage service.

        Args:
            settings: Application settings.
            s3_client: Optional injected client (for tests).
        """
        self._settings = settings
        self._s3_client: S3Client | None = s3_client

    def _get_client(self) -> S3Client:
        """Return an S3 client, raising if storage is not configured."""
        if not self._settings.s3_configured:
            raise StorageConfigurationError(
                "S3_BUCKET_NAME is not set. Configure object storage before uploading files.",
            )
        if self._s3_client is None:
            self._s3_client = S3Client(self._settings)
        return self._s3_client

    @staticmethod
    def _validate_key(key: str) -> str:
        """Validate and normalize an object key."""
        normalized = key.strip().lstrip("/")
        if not normalized or not _OBJECT_KEY_PATTERN.match(normalized):
            raise AppError(
                message="Invalid storage object key format.",
                code="VALIDATION_ERROR",
                status_code=422,
                details={"field": "key"},
            )
        return normalized

    @staticmethod
    def build_export_key(filename: str) -> str:
        """
        Build a key for PDF export assets.

        Args:
            filename: File name segment (e.g. calendar-export.pdf).

        Returns:
            Key under exports/ prefix with a unique id.
        """
        safe_name = re.sub(r"[^A-Za-z0-9._\-]", "_", filename) or "export.pdf"
        return f"exports/{uuid.uuid4()}/{safe_name}"

    def upload_bytes(self, key: str, data: bytes, content_type: str = "application/octet-stream") -> dict:
        """
        Upload raw bytes to object storage.

        Args:
            key: Storage object key.
            data: File content.
            content_type: MIME type.

        Returns:
            Metadata dict with key and bucket (no internal AWS ids).
        """
        client = self._get_client()
        object_key = self._validate_key(key)
        client.put_object(object_key, data, content_type)
        return {"key": object_key, "bucket": client.bucket_name, "content_type": content_type}

    def download_bytes(self, key: str) -> bytes:
        """
        Download an object as bytes.

        Args:
            key: Storage object key.

        Returns:
            File content bytes.
        """
        client = self._get_client()
        object_key = self._validate_key(key)
        return client.get_object_bytes(object_key)

    def object_exists(self, key: str) -> bool:
        """
        Return whether an object exists at the given key.

        Args:
            key: Storage object key.
        """
        client = self._get_client()
        object_key = self._validate_key(key)
        return client.head_object(object_key)

    def verify_roundtrip(self, payload: bytes) -> dict:
        """
        Upload a test payload and read it back for connectivity verification.

        Args:
            payload: Test bytes to store.

        Returns:
            Result metadata including the test key.
        """
        test_key = self.build_export_key("storage-verification.bin")
        self.upload_bytes(test_key, payload, content_type="application/octet-stream")
        retrieved = self.download_bytes(test_key)
        if retrieved != payload:
            raise StorageOperationError(
                message="Storage verification failed: retrieved content did not match.",
                code="STORAGE_VERIFICATION_FAILED",
            )
        return {"key": test_key, "verified": True, "byte_length": len(payload)}