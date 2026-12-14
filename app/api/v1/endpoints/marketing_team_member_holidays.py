"""Marketing Team Member holiday management routes."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.dependencies.auth import require_role
from app.models.user import User, UserRole
from app.repositories.audit_log_repository import AuditLogRepository
from app.repositories.holiday_repository import HolidayRepository
from app.schemas.common import ApiErrorResponse
from app.schemas.holiday import (
    HolidayCreateRequest,
    HolidayCreateSuccessResponse,
    HolidayData,
    HolidayDetailSuccessResponse,
    HolidayListData,
    HolidayListSuccessResponse,
    HolidayUpdateRequest,
    HolidayUpdateSuccessResponse,
)
from app.schemas.pagination import PaginationParams
from app.services.audit_log_service import AuditLogService
from app.services.holiday_service import HolidayService

router = APIRouter(
    prefix="/marketing-team-member",
    tags=["Marketing Team Member Holidays"],
)

MarketingMemberUser = Annotated[User, Depends(require_role(UserRole.MARKETING_TEAM_MEMBER))]

_ERROR_RESPONSES: dict[int, dict] = {
    400: {"model": ApiErrorResponse, "description": "Invalid date range or business rule."},
    401: {"model": ApiErrorResponse, "description": "Missing or invalid credentials."},
    403: {"model": ApiErrorResponse, "description": "Forbidden for non marketing-team-member."},
    404: {"model": ApiErrorResponse, "description": "Holiday not found."},
    409: {"model": ApiErrorResponse, "description": "Duplicate holiday name."},
    422: {"model": ApiErrorResponse, "description": "Request validation failed."},
    500: {"model": ApiErrorResponse, "description": "Unexpected server error."},
}


def get_holiday_service(db: Annotated[Session, Depends(get_db)]) -> HolidayService:
    """Provide a holiday service for the request."""
    return HolidayService(
        HolidayRepository(db),
        audit_log_service=AuditLogService(AuditLogRepository(db)),
    )


def get_pagination(
    page: int = Query(1, ge=1, description="Page number (1-based)."),
    limit: int = Query(20, ge=1, le=100, description="Page size (max 100)."),
) -> PaginationParams:
    """Parse pagination query parameters."""
    return PaginationParams(page=page, limit=limit)


@router.post(
    "/holidays",
    response_model=HolidayCreateSuccessResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a company holiday",
    description=(
        "Creates a company-wide holiday. Figma fields `unrecognized_field` and "
        "`unrecognized_fields` are accepted and ignored."
    ),
    responses=_ERROR_RESPONSES,
)
def create_holiday(
    body: HolidayCreateRequest,
    user: MarketingMemberUser,
    service: Annotated[HolidayService, Depends(get_holiday_service)],
) -> HolidayCreateSuccessResponse:
    """Create a new holiday."""
    holiday = service.create_holiday(body, actor_user_id=user.id)
    return HolidayCreateSuccessResponse(
        message="Holiday created.",
        data=HolidayData.from_holiday(holiday),
    )


@router.get(
    "/holidays",
    response_model=HolidayListSuccessResponse,
    status_code=status.HTTP_200_OK,
    summary="List company holidays",
    description="Returns paginated holidays with optional `search` on holiday name.",
    responses=_ERROR_RESPONSES,
)
def list_holidays(
    _user: MarketingMemberUser,
    service: Annotated[HolidayService, Depends(get_holiday_service)],
    pagination: Annotated[PaginationParams, Depends(get_pagination)],
    search: str | None = Query(default=None, description="Filter by holiday name substring."),
) -> HolidayListSuccessResponse:
    """List holidays with pagination and optional search."""
    rows, total = service.list_holidays(search=search, pagination=pagination)
    data = HolidayListData.from_page(
        rows,
        total=total,
        page=pagination.page,
        limit=pagination.limit,
    )
    return HolidayListSuccessResponse(
        message="Holidays retrieved successfully.",
        data=data,
    )


@router.get(
    "/holidays/{holiday_id}",
    response_model=HolidayDetailSuccessResponse,
    status_code=status.HTTP_200_OK,
    summary="Get holiday by id",
    description="Retrieves a single holiday. Returns 404 when the id does not exist.",
    responses=_ERROR_RESPONSES,
)
def get_holiday(
    holiday_id: uuid.UUID,
    _user: MarketingMemberUser,
    service: Annotated[HolidayService, Depends(get_holiday_service)],
) -> HolidayDetailSuccessResponse:
    """Return one holiday by id."""
    holiday = service.get_holiday(holiday_id)
    return HolidayDetailSuccessResponse(
        message="Holiday retrieved successfully.",
        data=HolidayData.from_holiday(holiday),
    )


@router.put(
    "/holidays/{holiday_id}",
    response_model=HolidayUpdateSuccessResponse,
    status_code=status.HTTP_200_OK,
    summary="Update a company holiday",
    description=(
        "Updates an existing holiday's name and/or date range. "
        "Duplicate names return 409. Unknown ids return 404. "
        "Requires marketing-team-member authentication."
    ),
    responses=_ERROR_RESPONSES,
)
def update_holiday(
    holiday_id: uuid.UUID,
    body: HolidayUpdateRequest,
    user: MarketingMemberUser,
    service: Annotated[HolidayService, Depends(get_holiday_service)],
) -> HolidayUpdateSuccessResponse:
    """Update holiday details."""
    holiday = service.update_holiday(holiday_id, body, actor_user_id=user.id)
    return HolidayUpdateSuccessResponse(
        message="Holiday updated successfully.",
        data=HolidayData.from_holiday(holiday),
    )