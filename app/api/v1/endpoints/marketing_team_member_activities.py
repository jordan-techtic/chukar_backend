"""Marketing Team Member activity routes."""

import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.dependencies.auth import require_role
from app.models.user import User, UserRole
from app.repositories.activity_repository import ActivityRepository
from app.schemas.activity import (
    ActivityCreateRequest,
    ActivityCreateSuccessResponse,
    ActivityData,
    ActivityListData,
    ActivityListQuery,
    ActivityListSuccessResponse,
    ActivityUpdateRequest,
    ActivityUpdateSuccessResponse,
)
from app.schemas.common import ApiErrorResponse
from app.services.activity_service import ActivityService

router = APIRouter(
    prefix="/marketing-team-member",
    tags=["Marketing Team Member Activities"],
)

MarketingMemberUser = Annotated[User, Depends(require_role(UserRole.MARKETING_TEAM_MEMBER))]

_ERROR_RESPONSES: dict[int, dict] = {
    400: {
        "model": ApiErrorResponse,
        "description": "Invalid activity type, end date, or date range format.",
    },
    401: {"model": ApiErrorResponse, "description": "Missing or invalid credentials."},
    403: {"model": ApiErrorResponse, "description": "Forbidden for non marketing-team-member."},
    404: {"model": ApiErrorResponse, "description": "Activity not found."},
    409: {
        "model": ApiErrorResponse,
        "description": "Duplicate activity name or title conflict.",
    },
    422: {"model": ApiErrorResponse, "description": "Request validation failed."},
    500: {"model": ApiErrorResponse, "description": "Unexpected server error."},
}


def get_activity_service(db: Annotated[Session, Depends(get_db)]) -> ActivityService:
    """Provide an activity service for the request."""
    return ActivityService(ActivityRepository(db))


def get_activity_list_query(
    search: str | None = Query(
        default=None,
        description="Search by name, date range, or description.",
    ),
    page: int = Query(1, ge=1, description="Page number (1-based)."),
    limit: int = Query(20, ge=1, le=100, description="Page size (max 100)."),
    sort: Literal["name", "date_range", "end_date", "created_at"] = Query(
        "created_at",
        description="Allow-listed sort field.",
    ),
) -> ActivityListQuery:
    """Parse activity list query parameters."""
    return ActivityListQuery(search=search, page=page, limit=limit, sort=sort)


@router.get(
    "/activities",
    response_model=ActivityListSuccessResponse,
    status_code=status.HTTP_200_OK,
    summary="List marketing activities",
    description=(
        "Returns paginated active activities for the monthly calendar profile menu. "
        "Supports `search`, `page`, `limit`, and allow-listed `sort`. "
        "Requires marketing-team-member authentication."
    ),
    responses=_ERROR_RESPONSES,
)
def list_activities(
    _user: MarketingMemberUser,
    service: Annotated[ActivityService, Depends(get_activity_service)],
    query: Annotated[ActivityListQuery, Depends(get_activity_list_query)],
) -> ActivityListSuccessResponse:
    """List marketing activities."""
    rows, total = service.list_activities(query)
    data = ActivityListData.from_page(rows, total=total, page=query.page, limit=query.limit)
    return ActivityListSuccessResponse(
        message="Activities retrieved successfully.",
        data=data,
    )


@router.post(
    "/activities",
    response_model=ActivityCreateSuccessResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a marketing activity",
    description=(
        "Creates a marketing activity using either the monthly-calendar contract "
        "(`name`, `date_range`, optional `description`) or the create-activity-popup "
        "contract (`activity_name`, `activity_type`, `description`, `end_date`, …). "
        "Duplicate names return 409 for calendar creates; popup creates use end-date scoped rules."
    ),
    responses=_ERROR_RESPONSES,
)
def create_activity(
    body: ActivityCreateRequest,
    user: MarketingMemberUser,
    service: Annotated[ActivityService, Depends(get_activity_service)],
) -> ActivityCreateSuccessResponse:
    """Create a new marketing calendar activity."""
    activity = service.create_activity(body, created_by_id=user.id)
    return ActivityCreateSuccessResponse(
        message="Activity created successfully.",
        data=ActivityData.from_activity(activity),
    )


@router.put(
    "/activities/{activity_id}",
    response_model=ActivityUpdateSuccessResponse,
    status_code=status.HTTP_200_OK,
    summary="Update a marketing activity",
    description="Updates an activity by id for the monthly calendar profile menu.",
    responses=_ERROR_RESPONSES,
)
def update_activity(
    activity_id: uuid.UUID,
    body: ActivityUpdateRequest,
    _user: MarketingMemberUser,
    service: Annotated[ActivityService, Depends(get_activity_service)],
) -> ActivityUpdateSuccessResponse:
    """Update an existing activity."""
    activity = service.update_activity(activity_id, body)
    return ActivityUpdateSuccessResponse(
        message="Activity updated successfully.",
        data=ActivityData.from_activity(activity),
    )


@router.delete(
    "/activities/{activity_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a marketing activity",
    description="Soft-deletes an activity by id.",
    responses=_ERROR_RESPONSES,
)
def delete_activity(
    activity_id: uuid.UUID,
    _user: MarketingMemberUser,
    service: Annotated[ActivityService, Depends(get_activity_service)],
) -> None:
    """Delete a marketing activity."""
    service.delete_activity(activity_id)