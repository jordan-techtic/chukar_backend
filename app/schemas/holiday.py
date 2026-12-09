"""Holiday API schemas."""

from datetime import date

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.common import ApiSuccessResponse
from app.schemas.pagination import PaginationMeta


class HolidayCreateRequest(BaseModel):
    """Create holiday payload."""

    model_config = ConfigDict(
        extra="ignore",
        json_schema_extra={
            "example": {
                "holiday_name": "Thanksgiving Day",
                "start_date": "2026-11-25",
                "end_date": "2026-11-25",
                "unrecognized_field": "string",
                "unrecognized_fields": "string",
            }
        },
    )

    holiday_name: str = Field(
        ...,
        min_length=1,
        max_length=120,
        description="Unique holiday name.",
        examples=["Thanksgiving Day"],
    )
    start_date: date = Field(..., description="Holiday start date (ISO 8601).", examples=["2026-11-25"])
    end_date: date = Field(..., description="Holiday end date (ISO 8601).", examples=["2026-11-25"])

    @model_validator(mode="after")
    def end_not_before_start(self) -> "HolidayCreateRequest":
        """Ensure end_date is on or after start_date."""
        if self.end_date < self.start_date:
            raise ValueError("end_date must be on or after start_date.")
        return self


class HolidayResponse(BaseModel):
    """Single holiday representation."""

    id: str = Field(..., description="Holiday UUID.")
    holiday_name: str
    start_date: str = Field(..., description="ISO 8601 date string.")
    end_date: str = Field(..., description="ISO 8601 date string.")


class HolidayListData(BaseModel):
    """Paginated holiday list payload."""

    holidays: list[HolidayResponse]
    items: list[HolidayResponse] = Field(..., description="Same as holidays for pagination clients.")
    total_count: int
    total: int
    page: int
    limit: int
    total_pages: int
    has_next: bool
    has_previous: bool

    @classmethod
    def from_page(
        cls,
        holidays: list[HolidayResponse],
        pagination: PaginationMeta,
    ) -> "HolidayListData":
        """Build list data from items and pagination metadata."""
        return cls(
            holidays=holidays,
            items=holidays,
            total_count=pagination.total_count,
            total=pagination.total,
            page=pagination.page,
            limit=pagination.limit,
            total_pages=pagination.total_pages,
            has_next=pagination.has_next,
            has_previous=pagination.has_previous,
        )


class HolidayCreateSuccessResponse(ApiSuccessResponse[HolidayResponse]):
    """201 response for holiday creation."""


class HolidayListSuccessResponse(ApiSuccessResponse[HolidayListData]):
    """200 response for holiday list."""


class HolidayDetailSuccessResponse(ApiSuccessResponse[HolidayResponse]):
    """200 response for single holiday retrieval."""