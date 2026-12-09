"""Marketing team member activity routes."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, Response
from sqlalchemy.orm import Session

from app.core.activity_types import ALLOWED_ACTIVITY_TYPES_LIST
from app.core.openapi import COMMON_ERROR_RESPONSES
from app.db.session import get_db
from app.dependencies.auth import require_role
from app.models.user import User, UserRole
from app.repositories.activity_repository import ActivityRepository
from app.schemas.activity import (
    ActivityCreateRequest,
    ActivityCreateSuccessResponse,
    ActivityListSuccessResponse,
    ActivityUpdateRequest,
    ActivityUpdateSuccessResponse,
)
from app.schemas.activity_sort import ALLOWED_ACTIVITY_SORT_FIELDS
from app.schemas.pagination import PaginationParams
from app.services.activity_service import ActivityService

router = APIRouter(
    prefix="/marketing-team-member",
    tags=["Marketing Team Member — Activities"],
)

marketing_team_member_user = require_role(UserRole.MARKETING_TEAM_MEMBER.value)


def get_activity_service(db: Annotated[Session, Depends(get_db)]) -> ActivityService:
    """Provide an activity service for the request."""
    return ActivityService(ActivityRepository(db))


@router.get(
    "/activities",
    response_model=ActivityListSuccessResponse,
    operation_id="listMarketingActivities",
    summary="List marketing activities",
    description=(
        "Returns paginated active activities for the monthly calendar with optional search, "
        "stable sort, and page/limit controls. Requires Bearer JWT with marketing-team-member "
        f"role. Allowed sort values: {', '.join(sorted(ALLOWED_ACTIVITY_SORT_FIELDS))}."
    ),
    responses={
        200: {"description": "Activities retrieved (may be empty)."},
        400: COMMON_ERROR_RESPONSES[400],
        401: COMMON_ERROR_RESPONSES[401],
        403: COMMON_ERROR_RESPONSES[403],
        422: COMMON_ERROR_RESPONSES[422],
        500: COMMON_ERROR_RESPONSES[500],
    },
)
def list_activities(
    _user: Annotated[User, Depends(marketing_team_member_user)],
    service: Annotated[ActivityService, Depends(get_activity_service)],
    search: Annotated[str | None, Query(description="Search name, date range, or description.")] = None,
    page: Annotated[int, Query(ge=1, description="Page number (1-based).", examples=[1])] = 1,
    limit: Annotated[
        int,
        Query(ge=1, le=100, description="Page size (max 100).", examples=[20]),
    ] = 20,
    sort: Annotated[str | None, Query(description="Sort field (allow-listed).")] = None,
) -> ActivityListSuccessResponse:
    """List activities with pagination, search, and sorting."""
    pagination = PaginationParams(page=page, limit=limit)
    data = service.list_activities(search=search, pagination=pagination, sort=sort)
    return ActivityListSuccessResponse(message="Activities retrieved successfully.", data=data)


@router.post(
    "/activities",
    response_model=ActivityCreateSuccessResponse,
    status_code=201,
    operation_id="createMarketingActivity",
    summary="Create a marketing activity",
    description=(
        "Creates an activity for the monthly calendar (`name`, `date_range`) or the "
        "create-activity-popup (`activity_type`, `activity_name`, `event_title`, "
        "`event_subtitle`, `description`, `end_date`). Duplicate names return 409. "
        f"Popup activity_type values: {', '.join(ALLOWED_ACTIVITY_TYPES_LIST)}."
    ),
    responses={
        201: {"description": "Activity created successfully."},
        400: COMMON_ERROR_RESPONSES[400],
        401: COMMON_ERROR_RESPONSES[401],
        403: COMMON_ERROR_RESPONSES[403],
        409: COMMON_ERROR_RESPONSES[409],
        422: COMMON_ERROR_RESPONSES[422],
        500: COMMON_ERROR_RESPONSES[500],
    },
)
def create_activity(
    body: ActivityCreateRequest,
    _user: Annotated[User, Depends(marketing_team_member_user)],
    service: Annotated[ActivityService, Depends(get_activity_service)],
) -> ActivityCreateSuccessResponse:
    """Create a new marketing activity."""
    created = service.create_activity(body)
    return ActivityCreateSuccessResponse(
        message="Activity created successfully.",
        data=created,
    )


@router.put(
    "/activities/{activity_id}",
    response_model=ActivityUpdateSuccessResponse,
    operation_id="updateMarketingActivity",
    summary="Update a marketing activity",
    description=(
        "Updates fields on an existing monthly calendar activity by id. Returns 404 when the "
        "activity does not exist or is inactive."
    ),
    responses={
        200: {"description": "Activity updated."},
        401: COMMON_ERROR_RESPONSES[401],
        403: COMMON_ERROR_RESPONSES[403],
        404: COMMON_ERROR_RESPONSES[404],
        409: COMMON_ERROR_RESPONSES[409],
        422: COMMON_ERROR_RESPONSES[422],
        500: COMMON_ERROR_RESPONSES[500],
    },
)
def update_activity(
    activity_id: Annotated[uuid.UUID, Path(description="Activity UUID.")],
    body: ActivityUpdateRequest,
    _user: Annotated[User, Depends(marketing_team_member_user)],
    service: Annotated[ActivityService, Depends(get_activity_service)],
) -> ActivityUpdateSuccessResponse:
    """Update an existing monthly calendar activity."""
    updated = service.update_activity(activity_id, body)
    return ActivityUpdateSuccessResponse(message="Activity updated successfully.", data=updated)


@router.delete(
    "/activities/{activity_id}",
    status_code=204,
    operation_id="deleteMarketingActivity",
    summary="Delete a marketing activity",
    description="Soft-deletes an activity by id. Responds with 204 and an empty body on success.",
    responses={
        204: {"description": "Activity deleted."},
        401: COMMON_ERROR_RESPONSES[401],
        403: COMMON_ERROR_RESPONSES[403],
        404: COMMON_ERROR_RESPONSES[404],
        500: COMMON_ERROR_RESPONSES[500],
    },
)
def delete_activity(
    activity_id: Annotated[uuid.UUID, Path(description="Activity UUID.")],
    _user: Annotated[User, Depends(marketing_team_member_user)],
    service: Annotated[ActivityService, Depends(get_activity_service)],
) -> Response:
    """Delete an activity."""
    service.delete_activity(activity_id)
    return Response(status_code=204)