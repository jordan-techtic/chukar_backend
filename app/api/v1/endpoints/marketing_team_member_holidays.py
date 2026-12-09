"""Marketing team member holiday management routes."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query
from sqlalchemy.orm import Session

from app.core.openapi import COMMON_ERROR_RESPONSES
from app.db.session import get_db
from app.dependencies.auth import require_role
from app.models.user import User, UserRole
from app.repositories.holiday_repository import HolidayRepository
from app.schemas.holiday import (
    HolidayCreateRequest,
    HolidayCreateSuccessResponse,
    HolidayDetailSuccessResponse,
    HolidayListSuccessResponse,
)
from app.schemas.pagination import PaginationParams
from app.services.holiday_service import HolidayService

router = APIRouter(
    prefix="/marketing-team-member",
    tags=["Marketing Team Member — Holidays"],
)

marketing_team_member_user = require_role(UserRole.MARKETING_TEAM_MEMBER.value)


def get_holiday_service(db: Annotated[Session, Depends(get_db)]) -> HolidayService:
    """Provide a holiday service for the request."""
    return HolidayService(HolidayRepository(db))


@router.post(
    "/holidays",
    response_model=HolidayCreateSuccessResponse,
    status_code=201,
    summary="Create a company holiday",
    description=(
        "Creates a company-wide holiday. Figma fields `unrecognized_field` and "
        "`unrecognized_fields` are accepted and ignored."
    ),
    operation_id="createCompanyHoliday",
    responses={
        201: {"description": "Holiday created."},
        400: COMMON_ERROR_RESPONSES[400],
        401: COMMON_ERROR_RESPONSES[401],
        403: COMMON_ERROR_RESPONSES[403],
        409: COMMON_ERROR_RESPONSES[409],
        422: COMMON_ERROR_RESPONSES[422],
        500: COMMON_ERROR_RESPONSES[500],
    },
)
def create_holiday(
    body: HolidayCreateRequest,
    _user: Annotated[User, Depends(marketing_team_member_user)],
    service: Annotated[HolidayService, Depends(get_holiday_service)],
) -> HolidayCreateSuccessResponse:
    """Create a new holiday."""
    created = service.create_holiday(body)
    return HolidayCreateSuccessResponse(message="Holiday created successfully.", data=created)


@router.get(
    "/holidays",
    response_model=HolidayListSuccessResponse,
    summary="List company holidays",
    description="Returns paginated holidays with optional `search` on holiday name.",
    operation_id="listCompanyHolidays",
    responses={
        200: {"description": "Holiday list returned (may be empty)."},
        401: COMMON_ERROR_RESPONSES[401],
        403: COMMON_ERROR_RESPONSES[403],
        422: COMMON_ERROR_RESPONSES[422],
        500: COMMON_ERROR_RESPONSES[500],
    },
)
def list_holidays(
    _user: Annotated[User, Depends(marketing_team_member_user)],
    service: Annotated[HolidayService, Depends(get_holiday_service)],
    search: Annotated[str | None, Query(description="Filter by holiday name substring.")] = None,
    page: Annotated[int, Query(ge=1, description="Page number.")] = 1,
    limit: Annotated[int, Query(ge=1, le=100, description="Page size (max 100).")] = 20,
) -> HolidayListSuccessResponse:
    """List holidays with pagination and optional search."""
    pagination = PaginationParams(page=page, limit=limit)
    data = service.list_holidays(search=search, pagination=pagination)
    return HolidayListSuccessResponse(message="Holidays retrieved successfully.", data=data)


@router.get(
    "/holidays/{holiday_id}",
    response_model=HolidayDetailSuccessResponse,
    summary="Get holiday by id",
    description="Retrieves a single holiday. Returns 404 when the id does not exist.",
    operation_id="getCompanyHolidayById",
    responses={
        200: {"description": "Holiday found."},
        401: COMMON_ERROR_RESPONSES[401],
        403: COMMON_ERROR_RESPONSES[403],
        404: COMMON_ERROR_RESPONSES[404],
        422: COMMON_ERROR_RESPONSES[422],
        500: COMMON_ERROR_RESPONSES[500],
    },
)
def get_holiday(
    holiday_id: Annotated[uuid.UUID, Path(description="Holiday UUID.")],
    _user: Annotated[User, Depends(marketing_team_member_user)],
    service: Annotated[HolidayService, Depends(get_holiday_service)],
) -> HolidayDetailSuccessResponse:
    """Return one holiday by id."""
    holiday = service.get_holiday(holiday_id)
    return HolidayDetailSuccessResponse(message="Holiday retrieved successfully.", data=holiday)