"""Holiday API schemas."""

from typing import Self

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.holiday import Holiday
from app.schemas.common import ApiSuccessResponse
from app.schemas.frontend_compat import FrontendUiFields
from app.schemas.pagination import PageMeta


class HolidayCreateRequest(BaseModel):
    """POST /marketing-team-member/holidays body."""

    model_config = ConfigDict(
        extra="ignore",
        json_schema_extra={
            "examples": [
                {
                    "holiday_name": "Thanksgiving Day",
                    "start_date": "2026-11-25",
                    "end_date": "2026-11-25",
                    "unrecognized_field": "ignored",
                    "unrecognized_fields": "ignored",
                }
            ]
        },
    )

    holiday_name: str = Field(
        ...,
        min_length=1,
        max_length=120,
        description="Unique holiday name.",
        examples=["Thanksgiving Day"],
    )
    start_date: str = Field(
        ...,
        description="Holiday start date (ISO 8601 YYYY-MM-DD).",
        examples=["2026-11-25"],
    )
    end_date: str = Field(
        ...,
        description="Holiday end date (ISO 8601 YYYY-MM-DD).",
        examples=["2026-11-25"],
    )

    @field_validator("holiday_name", mode="before")
    @classmethod
    def strip_name(cls, value: object) -> object:
        """Trim holiday name."""
        if isinstance(value, str):
            return value.strip()
        return value


class HolidayData(FrontendUiFields):
    """Holiday representation for API responses."""

    id: str = Field(..., description="Holiday UUID.")
    holiday_name: str = Field(..., description="Display name.", examples=["Thanksgiving Day"])
    name: str = Field(..., description="Alias for holiday_name for UI bindings.")
    title: str = Field(..., description="Alias for holiday_name for table title column.")
    start_date: str = Field(..., description="Start date YYYY-MM-DD.")
    end_date: str = Field(..., description="End date YYYY-MM-DD.")
    description: str | None = Field(default=None, description="Optional description.")

    @classmethod
    def from_holiday(cls, holiday: Holiday) -> Self:
        """Map ORM entity to response DTO."""
        return cls(
            id=str(holiday.id),
            holiday_name=holiday.holiday_name,
            name=holiday.holiday_name,
            title=holiday.holiday_name,
            start_date=holiday.start_date.isoformat(),
            end_date=holiday.end_date.isoformat(),
            description=holiday.description,
        )


class HolidayListData(BaseModel):
    """Paginated holiday list payload."""

    holidays: list[HolidayData] = Field(..., description="Holidays for the current page.")
    total_count: int = Field(..., description="Total holidays matching the query.")
    page: int
    limit: int
    total: int
    total_pages: int
    has_next: bool
    has_previous: bool

    @classmethod
    def from_page(
        cls,
        holidays: list[Holiday],
        *,
        total: int,
        page: int,
        limit: int,
    ) -> Self:
        """Build list response with pagination metadata."""
        meta = PageMeta.from_total(total=total, page=page, limit=limit)
        return cls(
            holidays=[HolidayData.from_holiday(item) for item in holidays],
            total_count=total,
            page=meta.page,
            limit=meta.limit,
            total=meta.total,
            total_pages=meta.total_pages,
            has_next=meta.has_next,
            has_previous=meta.has_previous,
        )


class HolidayCreateSuccessResponse(ApiSuccessResponse[HolidayData]):
    """201 response for holiday creation."""


class HolidayListSuccessResponse(ApiSuccessResponse[HolidayListData]):
    """200 response for holiday list."""


class HolidayDetailSuccessResponse(ApiSuccessResponse[HolidayData]):
    """200 response for holiday detail."""