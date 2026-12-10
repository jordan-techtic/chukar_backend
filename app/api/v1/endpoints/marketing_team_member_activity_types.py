"""Marketing team member activity type catalog routes."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.openapi import COMMON_ERROR_RESPONSES
from app.db.session import get_db
from app.dependencies.auth import require_role
from app.models.user import User, UserRole
from app.schemas.activity_type_catalog import (
    ActivityTypeCreateRequest,
    ActivityTypeCreateSuccessResponse,
)
from app.services.activity_type_catalog_service import ActivityTypeCatalogService

router = APIRouter(prefix="/marketing-team-member", tags=["Marketing Team Member — Activity Types"])


def get_activity_type_catalog_service(
    db: Annotated[Session, Depends(get_db)],
) -> ActivityTypeCatalogService:
    """Provide an activity type catalog service for the request."""
    return ActivityTypeCatalogService.from_session(db)


@router.post(
    "/activity-types",
    status_code=status.HTTP_201_CREATED,
    operation_id="createMarketingActivityType",
    summary="Create a marketing activity type",
    description=(
        "Creates a configurable activity type for the marketing calendar "
        "(activity name, description, color, category, and optional email subject or "
        "audience notes). Requires a Bearer JWT with the marketing-team-member role. "
        "Figma field `unrecognized_hex_input` is accepted and ignored."
    ),
    response_model=ActivityTypeCreateSuccessResponse,
    responses=COMMON_ERROR_RESPONSES,
)
def create_marketing_activity_type(
    body: ActivityTypeCreateRequest,
    db: Annotated[Session, Depends(get_db)],
    _user: Annotated[User, Depends(require_role(UserRole.marketing_team_member))],
    service: Annotated[ActivityTypeCatalogService, Depends(get_activity_type_catalog_service)],
) -> ActivityTypeCreateSuccessResponse:
    """Create a new activity type with validated details."""
    created = service.create(body)
    db.commit()
    return ActivityTypeCreateSuccessResponse(
        message="Activity type created successfully.",
        data=created,
    )