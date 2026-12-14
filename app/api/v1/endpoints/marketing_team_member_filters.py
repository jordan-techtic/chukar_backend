"""Marketing Team Member week calendar advance filter routes (CF-309)."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.repositories.activity_repository import ActivityRepository
from app.repositories.activity_type_repository import ActivityTypeRepository
from app.repositories.audit_log_repository import AuditLogRepository
from app.repositories.category_repository import CategoryRepository
from app.repositories.marketing_calendar_filter_repository import (
    MarketingCalendarFilterRepository,
)
from app.schemas.common import ApiErrorResponse
from app.schemas.marketing_calendar_filter import (
    CalendarFilterApplyRequest,
    CalendarFilterApplySuccessResponse,
    CalendarFilterPresetData,
    CalendarFilterPresetListData,
    CalendarFilterPresetListSuccessResponse,
    CalendarFilterResultData,
)
from app.services.audit_log_service import AuditLogService
from app.services.marketing_calendar_filter_service import (
    FilterApplyResult,
    MarketingCalendarFilterService,
)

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
    404: {"model": ApiErrorResponse, "description": "Filter preset not found."},
    409: {
        "model": ApiErrorResponse,
        "description": "The same id appears more than once in one request (duplicate criteria).",
    },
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
        audit_log_service=AuditLogService(AuditLogRepository(db)),
    )


FilterService = Annotated[MarketingCalendarFilterService, Depends(get_calendar_filter_service)]


def _result_data(outcome: FilterApplyResult, http_status: int) -> CalendarFilterResultData:
    return CalendarFilterResultData.build(
        preset=outcome.preset,
        results=outcome.results,
        created=outcome.created,
        status=http_status,
    )


@router.post(
    "/filters",
    response_model=CalendarFilterApplySuccessResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Apply advance calendar filters",
    description=(
        "Applies activity category and type filters and returns paginated matching "
        "activities in `data.results`. The (categories, types, email) combination is saved "
        "as a preset for the authenticated user: **201** when newly saved, **200** when the "
        "same preset already exists (re-applying or asking for another `page` is safe and "
        "idempotent). `page`/`limit` only paginate results and are not part of the preset. "
        "Every activity type must belong to one of the selected categories, otherwise 400 "
        "`FILTER_TYPE_CATEGORY_MISMATCH` (with the offending type ids in `error.details`). "
        "Repeating an id within one request returns 409 `DUPLICATE_FILTER_CRITERIA`. "
        "`data.status` mirrors the HTTP status; `data.created` tells whether it was saved."
    ),
    responses={**_ERROR_RESPONSES, 200: {"description": "Existing preset re-applied."}},
)
def apply_calendar_filters(
    body: CalendarFilterApplyRequest,
    user: AuthenticatedUser,
    service: FilterService,
    response: Response,
) -> CalendarFilterApplySuccessResponse:
    """Apply advance filters for the week calendar view."""
    outcome = service.apply_filters(user_id=user.id, payload=body)
    http_status = status.HTTP_201_CREATED if outcome.created else status.HTTP_200_OK
    response.status_code = http_status
    return CalendarFilterApplySuccessResponse(
        message="Filters applied successfully.",
        data=_result_data(outcome, http_status),
    )


@router.get(
    "/filters",
    response_model=CalendarFilterPresetListSuccessResponse,
    status_code=status.HTTP_200_OK,
    summary="List saved filter presets",
    description="Returns the authenticated user's saved advance filter presets.",
    responses=_ERROR_RESPONSES,
)
def list_calendar_filters(
    user: AuthenticatedUser,
    service: FilterService,
) -> CalendarFilterPresetListSuccessResponse:
    """List the user's saved filter presets."""
    presets = [
        CalendarFilterPresetData.from_preset(item)
        for item in service.list_presets(user_id=user.id)
    ]
    return CalendarFilterPresetListSuccessResponse(
        message="Filters retrieved successfully.",
        data=CalendarFilterPresetListData(
            filters=presets,
            items=presets,
            total_count=len(presets),
        ),
    )


@router.get(
    "/filters/{filter_id}/results",
    response_model=CalendarFilterApplySuccessResponse,
    status_code=status.HTTP_200_OK,
    summary="Apply a saved filter preset",
    description=(
        "Re-applies one of the user's saved presets and returns the requested page of "
        "matching activities. Read-only; 404 if the preset does not exist or belongs to "
        "another user."
    ),
    responses=_ERROR_RESPONSES,
)
def get_calendar_filter_results(
    filter_id: uuid.UUID,
    user: AuthenticatedUser,
    service: FilterService,
    page: int = Query(1, ge=1, description="Results page (1-based)."),
    limit: int = Query(20, ge=1, le=100, description="Results page size (max 100)."),
) -> CalendarFilterApplySuccessResponse:
    """Apply a saved preset with pagination."""
    outcome = service.apply_preset(user_id=user.id, filter_id=filter_id, page=page, limit=limit)
    return CalendarFilterApplySuccessResponse(
        message="Filters applied successfully.",
        data=_result_data(outcome, status.HTTP_200_OK),
    )


@router.delete(
    "/filters/{filter_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a saved filter preset",
    description="Deletes one of the user's saved presets. 404 if missing or not owned.",
    responses=_ERROR_RESPONSES,
)
def delete_calendar_filter(
    filter_id: uuid.UUID,
    user: AuthenticatedUser,
    service: FilterService,
) -> None:
    """Delete a saved preset."""
    service.delete_preset(user_id=user.id, filter_id=filter_id)
