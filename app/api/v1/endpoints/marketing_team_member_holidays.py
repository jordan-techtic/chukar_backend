"""Marketing team member company holiday routes."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.openapi import COMMON_ERROR_RESPONSES
from app.db.session import get_db
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.schemas.company_holiday import (
    HolidayCreateRequest,
    HolidayCreateSuccessResponse,
    HolidayListSuccessResponse,
    HolidayUpdateRequest,
    HolidayUpdateSuccessResponse,
)
from app.schemas.pagination import PaginationDep
from app.services.company_holiday_service import CompanyHolidayService

router = APIRouter(
    prefix="/marketing-team-member",
    tags=["Marketing Team Member — Holidays"],
)


def get_company_holiday_service(
    db: Annotated[Session, Depends(get_db)],
) -> CompanyHolidayService:
    return CompanyHolidayService.from_session(db)


@router.get(
    "/holidays",
    status_code=status.HTTP_200_OK,
    operation_id="listMarketingHolidays",
    summary="List company holidays",
    description=(
        "Returns paginated active company holidays with optional `search` on holiday name. "
        "Requires Bearer JWT authentication."
    ),
    response_model=HolidayListSuccessResponse,
    responses=COMMON_ERROR_RESPONSES,
)
def list_marketing_holidays(
    pagination: PaginationDep,
    user: Annotated[User, Depends(get_current_user)],
    service: Annotated[CompanyHolidayService, Depends(get_company_holiday_service)],
    search: str | None = Query(default=None, description="Filter holidays by name."),
) -> HolidayListSuccessResponse:
    _ = user
    data = service.list_holidays(search=search, pagination=pagination)
    return HolidayListSuccessResponse(data=data)


@router.post(
    "/holidays",
    status_code=status.HTTP_201_CREATED,
    operation_id="createMarketingHoliday",
    summary="Create a company holiday",
    description=(
        "Creates a holiday with unique name and ISO 8601 start/end dates. "
        "Returns 409 when the holiday name already exists. Requires authentication."
    ),
    response_model=HolidayCreateSuccessResponse,
    responses=COMMON_ERROR_RESPONSES,
)
def create_marketing_holiday(
    body: HolidayCreateRequest,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
    service: Annotated[CompanyHolidayService, Depends(get_company_holiday_service)],
) -> HolidayCreateSuccessResponse:
    _ = user
    created = service.create(body)
    db.commit()
    return HolidayCreateSuccessResponse(data=created)


@router.put(
    "/holidays/{holiday_id}",
    status_code=status.HTTP_200_OK,
    operation_id="updateMarketingHoliday",
    summary="Update a company holiday",
    description="Updates holiday name and/or dates. Returns 404 when the holiday is missing.",
    response_model=HolidayUpdateSuccessResponse,
    responses=COMMON_ERROR_RESPONSES,
)
def update_marketing_holiday(
    holiday_id: uuid.UUID,
    body: HolidayUpdateRequest,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
    service: Annotated[CompanyHolidayService, Depends(get_company_holiday_service)],
) -> HolidayUpdateSuccessResponse:
    _ = user
    updated = service.update(holiday_id, body)
    db.commit()
    return HolidayUpdateSuccessResponse(data=updated)