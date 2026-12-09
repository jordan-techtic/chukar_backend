"""Holiday business logic."""

import uuid

from app.exceptions.domain import ConflictError, NotFoundError
from app.models.holiday import Holiday
from app.repositories.holiday_repository import HolidayRepository
from app.schemas.holiday import HolidayCreateRequest, HolidayListData, HolidayResponse
from app.schemas.pagination import PaginationParams, build_pagination_meta


class HolidayService:
    """Create and query marketing calendar holidays."""

    def __init__(self, repository: HolidayRepository) -> None:
        self._repository = repository

    @staticmethod
    def _serialize(holiday: Holiday) -> HolidayResponse:
        """Map ORM holiday to API response."""
        return HolidayResponse(
            id=str(holiday.id),
            holiday_name=holiday.holiday_name,
            start_date=holiday.start_date.isoformat(),
            end_date=holiday.end_date.isoformat(),
        )

    def create_holiday(self, payload: HolidayCreateRequest) -> HolidayResponse:
        """
        Create a holiday with a unique name.

        Raises:
            ConflictError: When holiday_name is already used.
        """
        normalized_name = payload.holiday_name.strip()
        if self._repository.exists_by_name(normalized_name):
            raise ConflictError(
                message="A holiday with this name already exists.",
                code="HOLIDAY_NAME_ALREADY_EXISTS",
            )
        holiday = Holiday(
            holiday_name=normalized_name,
            start_date=payload.start_date,
            end_date=payload.end_date,
        )
        created = self._repository.create(holiday)
        return self._serialize(created)

    def list_holidays(self, search: str | None, pagination: PaginationParams) -> HolidayListData:
        """Return a paginated holiday list."""
        items, total = self._repository.list_holidays(
            search=search,
            offset=pagination.offset,
            limit=pagination.limit,
        )
        serialized = [self._serialize(item) for item in items]
        meta = build_pagination_meta(total=total, page=pagination.page, limit=pagination.limit)
        return HolidayListData.from_page(serialized, meta)

    def get_holiday(self, holiday_id: uuid.UUID) -> HolidayResponse:
        """
        Return a single holiday.

        Raises:
            NotFoundError: When the holiday does not exist.
        """
        holiday = self._repository.get_by_id(holiday_id)
        if holiday is None:
            raise NotFoundError("Holiday not found.")
        return self._serialize(holiday)