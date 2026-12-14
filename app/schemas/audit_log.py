"""Audit log list API schemas."""

from datetime import UTC, date, datetime, time
from typing import Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.audit_log import AuditLog
from app.models.user import User
from app.schemas.common import ApiSuccessResponse
from app.schemas.frontend_compat import FrontendUiFields
from app.schemas.pagination import PageMeta
from app.utils.datetime_parse import format_iso_datetime, parse_iso_date, parse_iso_datetime


def _parse_audit_bound(value: str) -> datetime:
    """Parse ISO date or datetime for audit log filtering."""
    try:
        return parse_iso_datetime(value)
    except ValueError:
        parsed_date = parse_iso_date(value)
        return datetime.combine(parsed_date, time.min, tzinfo=UTC)


class AuditLogListQuery(BaseModel):
    """Query parameters for GET /marketing-team-member/audit-logs."""

    start_date: str | None = Field(
        default=None,
        description="Filter range start (YYYY-MM-DD or ISO 8601 datetime).",
        examples=["2026-09-01T00:00:00Z"],
    )
    end_date: str | None = Field(
        default=None,
        description="Filter range end (YYYY-MM-DD or ISO 8601 datetime).",
        examples=["2026-09-30T23:59:59Z"],
    )
    page: int = Field(default=1, ge=1, description="Page number (1-based).")
    limit: int = Field(default=20, ge=1, le=100, description="Page size (max 100).")

    @property
    def offset(self) -> int:
        """SQL offset for the current page."""
        return (self.page - 1) * self.limit

    @model_validator(mode="after")
    def validate_range(self) -> Self:
        """Validate optional filter bounds."""
        start_bound: date | None = None
        end_bound: date | None = None
        if self.start_date:
            try:
                start_bound = _parse_audit_bound(self.start_date).date()
            except ValueError as exc:
                raise ValueError("start_date must be a valid ISO 8601 date or datetime.") from exc
        if self.end_date:
            try:
                end_bound = _parse_audit_bound(self.end_date).date()
            except ValueError as exc:
                raise ValueError("end_date must be a valid ISO 8601 date or datetime.") from exc
        if start_bound and end_bound and end_bound < start_bound:
            raise ValueError("end_date must be on or after start_date.")
        return self

    def parsed_datetime_range(self) -> tuple[datetime | None, datetime | None]:
        """Return parsed filter datetimes inclusive of full end day when date-only."""
        start: datetime | None = None
        end: datetime | None = None
        if self.start_date:
            try:
                start = parse_iso_datetime(self.start_date)
            except ValueError:
                start = datetime.combine(parse_iso_date(self.start_date), time.min, tzinfo=UTC)
        if self.end_date:
            try:
                end = parse_iso_datetime(self.end_date)
            except ValueError:
                end = datetime.combine(
                    parse_iso_date(self.end_date),
                    time.max.replace(microsecond=0),
                    tzinfo=UTC,
                )
        return start, end


class AuditLogEntryData(FrontendUiFields):
    """Single audit log row for the audit logs table."""

    id: str = Field(..., description="Audit log entry UUID.")
    timestamp: str = Field(..., description="Action timestamp (ISO 8601 UTC).")
    action: str = Field(..., description="Description of the action taken.")
    action_type: str = Field(..., description="Type of action.", examples=["Create"])
    user: str = Field(..., description="Display name of the user who performed the action.")
    status: str = Field(..., description="Outcome status.", examples=["SUCCESS"])
    system: str = Field(..., description="System where the action occurred.")
    title: str = Field(..., description="Alias of action for UI bindings.")

    @classmethod
    def from_log(cls, entry: AuditLog, *, user_display: str) -> Self:
        """Map ORM audit log to list DTO."""
        return cls(
            id=str(entry.id),
            timestamp=format_iso_datetime(entry.created_at),
            action=entry.action,
            action_type=entry.action_type,
            user=user_display,
            status=entry.status,
            system=entry.system,
            title=entry.action,
        )


class AuditLogListData(BaseModel):
    """Paginated audit log list."""

    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "logs": [
                        {
                            "id": "550e8400-e29b-41d4-a716-446655440099",
                            "timestamp": "2026-09-18T15:54:00Z",
                            "action": "Created campaign",
                            "action_type": "Create",
                            "user": "Amy Morse",
                            "status": "SUCCESS",
                            "system": "marketing-calendar",
                            "title": "Created campaign",
                        }
                    ],
                    "items": [
                        {
                            "id": "550e8400-e29b-41d4-a716-446655440099",
                            "timestamp": "2026-09-18T15:54:00Z",
                            "action": "Created campaign",
                            "action_type": "Create",
                            "user": "Amy Morse",
                            "status": "SUCCESS",
                            "system": "marketing-calendar",
                            "title": "Created campaign",
                        }
                    ],
                    "total_count": 1,
                    "page": 1,
                    "limit": 20,
                    "total": 1,
                    "total_pages": 1,
                    "has_next": False,
                    "has_previous": False,
                }
            ]
        }
    )

    logs: list[AuditLogEntryData] = Field(..., description="Audit logs for the current page.")
    items: list[AuditLogEntryData] = Field(
        ...,
        description="Alias of logs for pagination clients.",
    )
    total_count: int = Field(..., description="Total audit logs matching the query.")
    page: int = Field(..., description="Current page (1-based).")
    limit: int = Field(..., description="Page size.")
    total: int = Field(..., description="Total matching rows.")
    total_pages: int = Field(..., description="Total pages.")
    has_next: bool = Field(..., description="True if another page exists.")
    has_previous: bool = Field(..., description="True if a previous page exists.")

    @classmethod
    def from_page(
        cls,
        entries: list[AuditLogEntryData],
        *,
        total: int,
        page: int,
        limit: int,
    ) -> Self:
        """Build list response with pagination metadata."""
        meta = PageMeta.from_total(total=total, page=page, limit=limit)
        return cls(
            logs=entries,
            items=entries,
            total_count=total,
            page=meta.page,
            limit=meta.limit,
            total=meta.total,
            total_pages=meta.total_pages,
            has_next=meta.has_next,
            has_previous=meta.has_previous,
        )


class AuditLogListSuccessResponse(ApiSuccessResponse[AuditLogListData]):
    """200 response for audit log list."""

    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "success": True,
                    "message": "Audit logs retrieved successfully.",
                    "error": None,
                    "data": {
                        "logs": [
                            {
                                "id": "550e8400-e29b-41d4-a716-446655440099",
                                "timestamp": "2026-09-18T15:54:00Z",
                                "action": "Updated event",
                                "action_type": "Update",
                                "user": "Devon Clay",
                                "status": "SUCCESS",
                                "system": "marketing-calendar",
                                "title": "Updated event",
                            }
                        ],
                        "items": [],
                        "total_count": 1,
                        "page": 1,
                        "limit": 20,
                        "total": 1,
                        "total_pages": 1,
                        "has_next": False,
                        "has_previous": False,
                    },
                }
            ]
        }
    )


def format_user_display(user: User | None) -> str:
    """Resolve a display label for audit log user column."""
    if user is None:
        return "Unknown user"
    name = f"{user.first_name} {user.last_name}".strip()
    return name or user.email