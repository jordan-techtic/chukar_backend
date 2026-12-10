"""Company holiday business logic."""

from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.exceptions.domain import BadRequestError, ConflictError, NotFoundError
from app.models.company_holiday import CompanyHoliday
from app.repositories.company_holiday_repository import CompanyHolidayRepository
from app.schemas.company_holiday import (
    HolidayCreateRequest,
    HolidayListData,
    HolidayResponse,
    HolidayUpdateRequest,
)
from app.schemas.pagination import PaginationParams, build_pagination_meta
from app.utils.datetime_parse import format_iso8601_date, parse_iso8601_date


class CompanyHolidayService:
    """CRUD operations for company holidays."""

    def __init__(self, repository: CompanyHolidayRepository) -> None:
        self._repository = repository

    @classmethod
    def from_session(cls, db: Session) -> CompanyHolidayService:
        return cls(CompanyHolidayRepository(db))

    def _to_response(self, holiday: CompanyHoliday) -> HolidayResponse:
        status = "active" if holiday.is_active else "inactive"
        return HolidayResponse(
            id=holiday.id,
            holiday_name=holiday.holiday_name,
            name=holiday.holiday_name,
            title=holiday.holiday_name,
            start_date=format_iso8601_date(holiday.start_date),
            end_date=format_iso8601_date(holiday.end_date),
            status=status,
            description=holiday.description,
            company=holiday.company,
            link=None,
        )

    def _validate_date_range(self, start, end) -> None:
        if end < start:
            raise BadRequestError(
                "End date must be on or after the start date.",
                code="HOLIDAY_INVALID_DATE_RANGE",
            )

    def list_holidays(
        self,
        *,
        search: str | None,
        pagination: PaginationParams,
    ) -> HolidayListData:
        rows, total = self._repository.list_paginated(
            search=search,
            offset=pagination.offset,
            limit=pagination.limit,
        )
        meta = build_pagination_meta(total, pagination)
        responses = [self._to_response(row) for row in rows]
        return HolidayListData.build(responses, meta)

    def create(self, payload: HolidayCreateRequest) -> HolidayResponse:
        if self._repository.exists_by_name(payload.holiday_name):
            raise ConflictError(
                "A holiday with this name already exists.",
                code="HOLIDAY_NAME_ALREADY_EXISTS",
            )

        start = parse_iso8601_date(payload.start_date)
        end = parse_iso8601_date(payload.end_date)
        self._validate_date_range(start, end)

        entity = CompanyHoliday(
            holiday_name=payload.holiday_name,
            start_date=start,
            end_date=end,
            is_active=True,
        )
        saved = self._repository.create(entity)
        return self._to_response(saved)

    def update(self, holiday_id: uuid.UUID, payload: HolidayUpdateRequest) -> HolidayResponse:
        holiday = self._repository.get_active_by_id(holiday_id)
        if holiday is None:
            raise NotFoundError("Holiday not found.")

        if payload.holiday_name is not None:
            if self._repository.exists_by_name(payload.holiday_name, exclude_id=holiday.id):
                raise ConflictError(
                    "A holiday with this name already exists.",
                    code="HOLIDAY_NAME_ALREADY_EXISTS",
                )
            holiday.holiday_name = payload.holiday_name
        if payload.start_date is not None:
            holiday.start_date = parse_iso8601_date(payload.start_date)
        if payload.end_date is not None:
            holiday.end_date = parse_iso8601_date(payload.end_date)

        self._validate_date_range(holiday.start_date, holiday.end_date)

        refreshed = self._repository.refresh(holiday)
        return self._to_response(refreshed)