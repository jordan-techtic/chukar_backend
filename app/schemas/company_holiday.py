"""Company holiday API schemas."""

from __future__ import annotations

import uuid
from typing import Any, Self

from pydantic import BaseModel, Field, field_validator, model_validator

from app.schemas.pagination import PaginationMeta
from app.utils.datetime_parse import format_iso8601_date, parse_iso8601_date


class HolidayCreateRequest(BaseModel):
    """Create holiday payload."""

    model_config = {
        "json_schema_extra": {
            "example": {
                "holiday_name": "4th of July",
                "start_date": "2026-07-04",
                "end_date": "2026-07-04",
            }
        }
    }

    holiday_name: str = Field(..., min_length=1, max_length=100, description="Unique holiday name.")
    start_date: str = Field(..., description="ISO 8601 start date (YYYY-MM-DD).")
    end_date: str = Field(..., description="ISO 8601 end date (YYYY-MM-DD).")

    @field_validator("holiday_name", "start_date", "end_date", mode="before")
    @classmethod
    def trim_strings(cls, value: Any) -> Any:
        if isinstance(value, str):
            return value.strip()
        return value

    @field_validator("start_date", "end_date")
    @classmethod
    def validate_dates(cls, value: str) -> str:
        parse_iso8601_date(value)
        return value

    @model_validator(mode="after")
    def end_on_or_after_start(self) -> Self:
        start = parse_iso8601_date(self.start_date)
        end = parse_iso8601_date(self.end_date)
        if end < start:
            raise ValueError("end_date must be on or after start_date")
        return self


class HolidayUpdateRequest(BaseModel):
    """Partial holiday update."""

    holiday_name: str | None = Field(default=None, min_length=1, max_length=100)
    start_date: str | None = Field(default=None, description="ISO 8601 start date.")
    end_date: str | None = Field(default=None, description="ISO 8601 end date.")

    @field_validator("holiday_name", "start_date", "end_date", mode="before")
    @classmethod
    def trim_optional(cls, value: Any) -> Any:
        if isinstance(value, str):
            stripped = value.strip()
            return stripped or None
        return value

    @field_validator("start_date", "end_date")
    @classmethod
    def validate_optional_dates(cls, value: str | None) -> str | None:
        if value is None:
            return None
        parse_iso8601_date(value)
        return value

    @model_validator(mode="after")
    def require_field(self) -> Self:
        if self.holiday_name is None and self.start_date is None and self.end_date is None:
            raise ValueError("At least one field must be provided to update a holiday")
        return self


class HolidayResponse(BaseModel):
    """Holiday record for list and detail responses."""

    id: uuid.UUID
    holiday_name: str
    name: str = Field(description="Display name alias for UI tables.")
    title: str = Field(description="Title alias for UI headers.")
    start_date: str
    end_date: str
    status: str = Field(description="Holiday status: active or inactive.")
    description: str | None = None
    company: str
    link: str | None = Field(default=None, description="Optional detail link for the holiday row.")


class HolidayListData(BaseModel):
    """Paginated holiday list."""

    holidays: list[HolidayResponse]
    items: list[HolidayResponse]
    total: int
    total_count: int
    page: int
    limit: int
    total_pages: int
    has_next: bool
    has_previous: bool

    @classmethod
    def build(cls, holidays: list[HolidayResponse], meta: PaginationMeta) -> HolidayListData:
        return cls(
            holidays=holidays,
            items=holidays,
            total=meta.total,
            total_count=meta.total_count,
            page=meta.page,
            limit=meta.limit,
            total_pages=meta.total_pages,
            has_next=meta.has_next,
            has_previous=meta.has_previous,
        )


class HolidayCreateSuccessResponse(BaseModel):
    success: bool = True
    message: str = "Holiday created successfully."
    data: HolidayResponse


class HolidayUpdateSuccessResponse(BaseModel):
    success: bool = True
    message: str = "Holiday updated successfully."
    data: HolidayResponse


class HolidayListSuccessResponse(BaseModel):
    success: bool = True
    message: str = "Holidays retrieved successfully."
    data: HolidayListData