"""Amazon S3 storage adapter for marketing assets."""

from __future__ import annotations

import logging

from app.core.config import Settings, get_settings

logger = logging.getLogger(__name__)


class S3Client:
    """Optional S3 helper for event image storage."""

    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings or get_settings()

    def is_configured(self) -> bool:
        """Return whether AWS credentials and bucket are configured."""
        return bool(
            self._settings.aws_access_key_id
            and self._settings.aws_secret_access_key
            and self._settings.aws_s3_bucket,
        )

    def build_public_url(self, object_key: str) -> str | None:
        """Build a public object URL when bucket settings exist."""
        if not self.is_configured():
            return None
        bucket = self._settings.aws_s3_bucket
        region = self._settings.aws_region
        key = object_key.lstrip("/")
        return f"https://{bucket}.s3.{region}.amazonaws.com/{key}"