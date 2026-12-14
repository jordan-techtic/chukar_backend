"""Marketing Team Member activity type routes."""

from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.dependencies.auth import require_role
from app.models.user import User, UserRole
from app.repositories.activity_type_repository import ActivityTypeRepository
from app.repositories.audit_log_repository import AuditLogRepository
from app.schemas.activity_type import (
    ActivityTypeCreateRequest,
    ActivityTypeCreateSuccessResponse,
    ActivityTypeData,
)
from app.schemas.common import ApiErrorResponse
from app.services.activity_type_service import ActivityTypeService
from app.services.audit_log_service import AuditLogService

router = APIRouter(
    prefix="/marketing-team-member",
    tags=["Marketing Team Member Activity Types"],
)

MarketingMemberUser = Annotated[User, Depends(require_role(UserRole.MARKETING_TEAM_MEMBER))]

_ERROR_RESPONSES: dict[int, dict] = {
    400: {
        "model": ApiErrorResponse,
        "description": "Invalid business input (e.g. field too long).",
    },
    401: {"model": ApiErrorResponse, "description": "Missing or invalid credentials."},
    403: {"model": ApiErrorResponse, "description": "Forbidden for non marketing-team-member."},
    409: {"model": ApiErrorResponse, "description": "Duplicate activity type name."},
    422: {"model": ApiErrorResponse, "description": "Request validation failed."},
    500: {"model": ApiErrorResponse, "description": "Unexpected server error."},
}


def get_activity_type_service(db: Annotated[Session, Depends(get_db)]) -> ActivityTypeService:
    """Provide an activity type service for the request."""
    return ActivityTypeService(
        ActivityTypeRepository(db),
        audit_log_service=AuditLogService(AuditLogRepository(db)),
    )


@router.post(
    "/activity-types",
    response_model=ActivityTypeCreateSuccessResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a marketing activity type",
    description=(
        "Creates a new activity type for the marketing calendar. "
        "Requires the `marketing-team-member` role. "
        "Figma field `unrecognized_hex_input` is accepted and ignored."
    ),
    responses=_ERROR_RESPONSES,
)
def create_activity_type(
    body: ActivityTypeCreateRequest,
    user: MarketingMemberUser,
    service: Annotated[ActivityTypeService, Depends(get_activity_type_service)],
) -> ActivityTypeCreateSuccessResponse:
    """Create a new activity type."""
    activity_type = service.create_activity_type(body, actor_user_id=user.id)
    return ActivityTypeCreateSuccessResponse(
        message="Activity type created successfully.",
        data=ActivityTypeData.from_activity_type(activity_type),
    )