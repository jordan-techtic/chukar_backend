"""Holiday management business logic."""

import uuid

from app.exceptions.domain import BadRequestError, ConflictError, NotFoundError
from app.models.holiday import Holiday
from app.repositories.holiday_repository import HolidayRepository
from app.schemas.holiday import HolidayCreateRequest, HolidayUpdateRequest
from app.schemas.pagination import PaginationParams
from app.utils.datetime_parse import parse_iso_date


class HolidayService:
    """Use cases for company holidays."""

    def __init__(self, holiday_repository: HolidayRepository) -> None:
        self._holidays = holiday_repository

    def create_holiday(self, payload: HolidayCreateRequest) -> Holiday:
        """Create a holiday after validation."""
        try:
            start = parse_iso_date(payload.start_date)
            end = parse_iso_date(payload.end_date)
        except ValueError as exc:
            raise BadRequestError(
                "Invalid date format. Use ISO 8601 YYYY-MM-DD.",
                code="VALIDATION_ERROR",
                fields={"start_date": "Invalid date format."},
            ) from exc
        if end < start:
            raise BadRequestError(
                "End date must be on or after start date.",
                code="INVALID_DATE_RANGE",
                fields={"end_date": "End date must be on or after start date."},
            )

        if self._holidays.get_by_name(payload.holiday_name):
            raise ConflictError(
                "A holiday with this name already exists.",
                code="HOLIDAY_NAME_EXISTS",
            )

        holiday = Holiday(
            holiday_name=payload.holiday_name,
            start_date=start,
            end_date=end,
            is_active=True,
        )
        return self._holidays.create(holiday)

    def get_holiday(self, holiday_id: uuid.UUID) -> Holiday:
        """Return one holiday or raise not found."""
        holiday = self._holidays.get_by_id(holiday_id)
        if holiday is None:
            raise NotFoundError("Holiday not found.", code="HOLIDAY_NOT_FOUND")
        return holiday

    def list_holidays(
        self,
        *,
        search: str | None,
        pagination: PaginationParams,
    ) -> tuple[list[Holiday], int]:
        """List holidays with optional name search."""
        return self._holidays.list_active(
            search=search,
            offset=pagination.offset,
            limit=pagination.limit,
        )

    def update_holiday(self, holiday_id: uuid.UUID, payload: HolidayUpdateRequest) -> Holiday:
        """Update holiday fields after validation."""
        holiday = self._holidays.get_by_id(holiday_id)
        if holiday is None:
            raise NotFoundError("Holiday not found.", code="HOLIDAY_NOT_FOUND")

        new_name = payload.holiday_name if payload.holiday_name is not None else holiday.holiday_name
        new_start = holiday.start_date
        new_end = holiday.end_date

        if payload.start_date is not None:
            try:
                new_start = parse_iso_date(payload.start_date)
            except ValueError as exc:
                raise BadRequestError(
                    "Invalid date format. Use ISO 8601 YYYY-MM-DD.",
                    code="VALIDATION_ERROR",
                    fields={"start_date": "Invalid date format."},
                ) from exc

        if payload.end_date is not None:
            try:
                new_end = parse_iso_date(payload.end_date)
            except ValueError as exc:
                raise BadRequestError(
                    "Invalid date format. Use ISO 8601 YYYY-MM-DD.",
                    code="VALIDATION_ERROR",
                    fields={"end_date": "Invalid date format."},
                ) from exc

        if new_end < new_start:
            raise BadRequestError(
                "End date must be on or after start date.",
                code="INVALID_DATE_RANGE",
                fields={"end_date": "End date must be on or after start date."},
            )

        if new_name != holiday.holiday_name and self._holidays.get_by_name(
            new_name,
            exclude_id=holiday_id,
        ):
            raise ConflictError(
                "A holiday with this name already exists.",
                code="HOLIDAY_NAME_EXISTS",
            )

        holiday.holiday_name = new_name
        holiday.start_date = new_start
        holiday.end_date = new_end
        return self._holidays.save(holiday)