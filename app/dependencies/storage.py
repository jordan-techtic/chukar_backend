"""FastAPI dependencies for object storage."""

from typing import Annotated

from fastapi import Depends

from app.core.config import Settings, get_settings
from app.services.storage_service import StorageService


def get_storage_service(settings: Annotated[Settings, Depends(get_settings)]) -> StorageService:
    """Build a StorageService for the current settings (not cached: settings may change)."""
    return StorageService(settings)
