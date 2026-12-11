"""Marketing Team Member week calendar advance filter routes."""

from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.repositories.activity_repository import ActivityRepository
from app.repositories.activity_type_repository import ActivityTypeRepository
from app.repositories.category_repository import CategoryRepository
from app.repositories.marketing_calendar_filter_repository import (
    MarketingCalendarFilterRepository,
)
from app.schemas.common import ApiErrorResponse
from app.schemas.marketing_calendar_filter import (
    CalendarFilterApplyRequest,
    CalendarFilterApplySuccessResponse,
    CalendarFilterResultData,
)
from app.services.marketing_calendar_filter_service import MarketingCalendarFilterService

router = APIRouter(
    prefix="/marketing-team-member",
    tags=["Marketing Team Member Week Calendar"],
)

AuthenticatedUser = Annotated[User, Depends(get_current_user)]

_ERROR_RESPONSES: dict[int, dict] = {
    400: {
        "model": ApiErrorResponse,
        "description": "Invalid category or type id, or category/type mismatch.",
    },
    401: {"model": ApiErrorResponse, "description": "Missing or invalid credentials."},
    409: {"model": ApiErrorResponse, "description": "Duplicate filter preset."},
    422: {"model": ApiErrorResponse, "description": "Request validation failed."},
    500: {"model": ApiErrorResponse, "description": "Unexpected server error."},
}


def get_calendar_filter_service(
    db: Annotated[Session, Depends(get_db)],
) -> MarketingCalendarFilterService:
    """Provide advance filter service for the request."""
    return MarketingCalendarFilterService(
        CategoryRepository(db),
        ActivityTypeRepository(db),
        ActivityRepository(db),
        MarketingCalendarFilterRepository(db),
    )


@router.post(
    "/filters",
    response_model=CalendarFilterApplySuccessResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Apply advance calendar filters",
    description=(
        "Applies activity category and type filters to the marketing calendar, "
        "persists the combination for the authenticated user, and returns paginated "
        "matching activities in `data.results`. Requires `activity_categories` and "
        "`activity_types` (UUID arrays) and the Figma `email` field (valid email). "
        "Duplicate combinations return 409. Filtered activity rows include `status` "
        "200 inside `data` for clients that expect a 200-style payload alongside HTTP 201."
    ),
    responses=_ERROR_RESPONSES,
)
def apply_calendar_filters(
    body: CalendarFilterApplyRequest,
    user: AuthenticatedUser,
    service: Annotated[MarketingCalendarFilterService, Depends(get_calendar_filter_service)],
) -> CalendarFilterApplySuccessResponse:
    """Apply advance filters for the week calendar view."""
    preset, results = service.apply_filters(user_id=user.id, payload=body)
    data = CalendarFilterResultData.build(
        filter_id=preset.id,
        email=preset.email,
        results=results,
    )
    return CalendarFilterApplySuccessResponse(
        message="Filters applied successfully.",
        data=data,
    )