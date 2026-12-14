"""Object storage service for PDF exports and uploaded assets (CF-287)."""

import io
import re
import uuid
from collections.abc import Iterator
from typing import IO, Any

from app.clients.s3_client import S3Client
from app.core.config import Settings
from app.exceptions.infrastructure import (
    StorageConfigurationError,
    StorageOperationError,
    StoragePayloadTooLargeError,
    StorageValidationError,
)

# Key prefixes the app writes to (the Terraform IAM policy grants exactly these).
UPLOAD_PREFIX = "uploads/"
EXPORT_PREFIX = "exports/"
HEALTHCHECK_PREFIX = "healthchecks/"
ALLOWED_PREFIXES = (UPLOAD_PREFIX, EXPORT_PREFIX)

_OBJECT_KEY_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._\-/]{0,1023}$")
_SAFE_FILENAME = re.compile(r"[^A-Za-z0-9._\-]")


def normalize_content_type(content_type: str | None) -> str:
    """Lower-case MIME type without parameters (``text/plain; charset=x`` -> ``text/plain``)."""
    return (content_type or "").split(";", 1)[0].strip().lower()


class StorageService:
    """Application-facing storage API backed by S3.

    Build one per request/use (``Depends(get_storage_service)``); it reads the current
    Settings, while the underlying boto3 client is pooled in ``app.clients.s3_client``.
    """

    def __init__(self, settings: Settings, s3_client: S3Client | None = None) -> None:
        self._settings = settings
        self._s3_client = s3_client

    @property
    def max_upload_bytes(self) -> int:
        """Configured maximum upload size."""
        return self._settings.storage_max_upload_bytes

    def _client(self) -> S3Client:
        if not self._settings.s3_configured:
            raise StorageConfigurationError(
                "S3_BUCKET_NAME is not set. Configure object storage before using it."
            )
        if self._s3_client is None:
            self._s3_client = S3Client(self._settings)
        return self._s3_client

    @staticmethod
    def validate_key(key: str, *, prefixes: tuple[str, ...] = ALLOWED_PREFIXES) -> str:
        """Validate an object key: safe characters, no ``..`` segments, allowed prefix."""
        normalized = (key or "").strip().lstrip("/")
        if (
            not _OBJECT_KEY_PATTERN.match(normalized)
            or any(part in ("", ".", "..") for part in normalized.split("/"))
            or not normalized.startswith(prefixes)
        ):
            raise StorageValidationError(
                "Invalid storage object key.", fields={"key": "invalid object key"}
            )
        return normalized

    @staticmethod
    def build_key(filename: str | None, *, prefix: str = UPLOAD_PREFIX) -> str:
        """Build a unique key ``<prefix><uuid>/<sanitized filename>``."""
        safe = _SAFE_FILENAME.sub("_", (filename or "").rsplit("/", 1)[-1])[:200].lstrip(".")
        return f"{prefix}{uuid.uuid4()}/{safe or 'file.bin'}"

    def validate_content_type(self, content_type: str | None) -> str:
        """Return the normalized MIME type or raise if not in STORAGE_ALLOWED_CONTENT_TYPES."""
        normalized = normalize_content_type(content_type)
        allowed = {c.lower() for c in self._settings.storage_allowed_content_types}
        if normalized not in allowed:
            raise StorageValidationError(
                "File type is not allowed.",
                code="UNSUPPORTED_MEDIA_TYPE",
                fields={"file": f"allowed types: {', '.join(sorted(allowed))}"},
            )
        return normalized

    def check_size(self, size: int) -> None:
        """Raise when ``size`` is empty or exceeds the configured maximum."""
        if size <= 0:
            raise StorageValidationError("Uploaded file is empty.", fields={"file": "empty"})
        if size > self.max_upload_bytes:
            raise StoragePayloadTooLargeError(self.max_upload_bytes)

    def upload_fileobj(
        self,
        fileobj: IO[bytes],
        *,
        filename: str | None,
        content_type: str | None,
        prefix: str = UPLOAD_PREFIX,
    ) -> dict[str, Any]:
        """Validate type/size and stream a seekable file object to S3."""
        normalized_type = self.validate_content_type(content_type)
        fileobj.seek(0, io.SEEK_END)
        size = fileobj.tell()
        fileobj.seek(0)
        self.check_size(size)
        client = self._client()
        key = self.build_key(filename, prefix=prefix)
        client.upload_fileobj(key, fileobj, normalized_type)
        return {
            "key": key,
            "bucket": client.bucket_name,
            "content_type": normalized_type,
            "size_bytes": size,
        }

    def upload_bytes(
        self, data: bytes, *, filename: str, content_type: str, prefix: str = EXPORT_PREFIX
    ) -> dict[str, Any]:
        """Upload in-memory bytes (e.g. a generated PDF export)."""
        return self.upload_fileobj(
            io.BytesIO(data), filename=filename, content_type=content_type, prefix=prefix
        )

    def open_download(self, key: str) -> tuple[Iterator[bytes], int | None]:
        """Return (chunk iterator, content length) for streaming an object."""
        client = self._client()
        chunks, length, _ = client.open_object(self.validate_key(key))
        return chunks, length

    def download_bytes(self, key: str) -> bytes:
        """Download an object fully into memory."""
        return self._client().get_object_bytes(self.validate_key(key))

    def object_exists(self, key: str) -> bool:
        """True when the object exists."""
        return self._client().object_exists(self.validate_key(key))

    def verify_roundtrip(self, payload: bytes = b"chukar-storage-verification") -> dict[str, Any]:
        """Write, read back and delete a probe object under ``healthchecks/``."""
        client = self._client()
        key = self.build_key("probe.bin", prefix=HEALTHCHECK_PREFIX)
        client.upload_fileobj(key, io.BytesIO(payload), "application/octet-stream")
        try:
            retrieved = client.get_object_bytes(key)
        finally:
            client.delete_object(key)
        if retrieved != payload:
            raise StorageOperationError(
                "Storage verification failed: retrieved content did not match.",
                code="STORAGE_VERIFICATION_FAILED",
            )
        return {"key": key, "verified": True, "byte_length": len(payload)}
