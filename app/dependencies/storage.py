"""FastAPI dependencies for object storage."""

from functools import lru_cache

from app.core.config import Settings, get_settings
from app.services.storage_service import StorageService


@lru_cache
def get_storage_service() -> StorageService:
    """Return a cached StorageService instance."""
    return StorageService(get_settings())


def get_storage_service_override(settings: Settings) -> StorageService:
    """Build a storage service for the given settings (testing)."""
    return StorageService(settings)