"""Marketing Team Member unified calendar and notes routes."""

import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, status
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.dependencies.auth import require_role
from app.models.user import User, UserRole
from app.repositories.audit_log_repository import AuditLogRepository
from app.repositories.calendar_note_repository import CalendarNoteRepository
from app.repositories.marketing_calendar_repository import MarketingCalendarRepository
from app.repositories.user_repository import UserRepository
from app.schemas.calendar_note import (
    CalendarNoteCreateRequest,
    CalendarNoteCreateSuccessResponse,
    CalendarNoteData,
    CalendarNoteUpdateRequest,
    CalendarNoteUpdateSuccessResponse,
)
from app.schemas.common import ApiErrorResponse
from app.schemas.marketing_calendar import (
    CalendarCombinedSuccessResponse,
    CalendarListData,
    CalendarListQuery,
    HistoricalCalendarListData,
)
from app.services.audit_log_service import AuditLogService
from app.services.calendar_note_service import CalendarNoteService
from app.services.marketing_calendar_service import MarketingCalendarService

router = APIRouter(
    prefix="/marketing-team-member",
    tags=["Marketing Team Member Calendar"],
)

MarketingMemberUser = Annotated[User, Depends(require_role(UserRole.MARKETING_TEAM_MEMBER))]

_ERROR_RESPONSES: dict[int, dict] = {
    400: {"model": ApiErrorResponse, "description": "Invalid business input."},
    401: {"model": ApiErrorResponse, "description": "Missing or invalid credentials."},
    403: {"model": ApiErrorResponse, "description": "Forbidden for non marketing-team-member."},
    404: {"model": ApiErrorResponse, "description": "Note not found."},
    409: {"model": ApiErrorResponse, "description": "Duplicate note title."},
    422: {"model": ApiErrorResponse, "description": "Request validation failed."},
    500: {"model": ApiErrorResponse, "description": "Unexpected server error."},
}


def get_note_service(db: Annotated[Session, Depends(get_db)]) -> CalendarNoteService:
    """Provide a calendar note service."""
    return CalendarNoteService(
        CalendarNoteRepository(db),
        UserRepository(db),
        audit_log_service=AuditLogService(AuditLogRepository(db)),
    )


def get_calendar_service(db: Annotated[Session, Depends(get_db)]) -> MarketingCalendarService:
    """Provide unified calendar feed service."""
    return MarketingCalendarService(MarketingCalendarRepository(db))


def get_calendar_list_query(
    view: Literal["feed", "historical"] = Query(
        default="feed",
        description=(
            "Response shape: `feed` for events/notes (default) or `historical` for "
            "week-calendar activities with financial metrics."
        ),
        examples=["feed"],
    ),
    search: str | None = Query(
        default=None,
        max_length=100,
        description="Search calendar titles and text (both views; max 100 characters).",
    ),
    start_date: str | None = Query(
        default=None,
        description="Filter range start (YYYY-MM-DD or ISO 8601 datetime).",
    ),
    end_date: str | None = Query(
        default=None,
        description="Filter range end (YYYY-MM-DD or ISO 8601 datetime).",
    ),
    page: int = Query(1, ge=1, description="Page number (1-based)."),
    limit: int = Query(20, ge=1, le=100, description="Page size (max 100)."),
) -> CalendarListQuery:
    """Parse calendar list query parameters."""
    try:
        return CalendarListQuery(
            view=view,
            search=search,
            start_date=start_date,
            end_date=end_date,
            page=page,
            limit=limit,
        )
    except ValidationError as exc:
        raise RequestValidationError(exc.errors()) from exc


@router.get(
    "/calendar",
    response_model=CalendarCombinedSuccessResponse,
    status_code=status.HTTP_200_OK,
    summary="List calendar feed or historical activities",
    description=(
        "Default `view=feed` returns a paginated feed of active calendar events and notes "
        "with optional `search`, `start_date`, and `end_date`. "
        "`view=historical` returns paginated marketing activities (team-wide) for the "
        "week-calendar historical screen, each with `name`, `date` (scheduled_date, else "
        "end_date -- the same date used by `start_date`/`end_date` filtering and sorting) "
        "and `financial_metric` (Klaviyo revenue by campaign code, or null with "
        "`data_source_status` explaining why). A date-only `end_date` includes that whole "
        "day. Requires the `marketing-team-member` role."
    ),
    responses=_ERROR_RESPONSES,
)
def list_calendar(
    _user: MarketingMemberUser,
    service: Annotated[MarketingCalendarService, Depends(get_calendar_service)],
    query: Annotated[CalendarListQuery, Depends(get_calendar_list_query)],
) -> CalendarCombinedSuccessResponse:
    """List calendar data for feed or historical week-calendar views."""
    if query.view == "historical":
        rows, total, source_status = service.list_historical_activities(query)
        data = HistoricalCalendarListData.from_page(
            rows,
            total=total,
            page=query.page,
            limit=query.limit,
            data_source_status=source_status,
        )
        return CalendarCombinedSuccessResponse(
            message="Historical calendar activities retrieved successfully.",
            data=data,
        )

    rows, total = service.list_calendar(query)
    data = CalendarListData.from_page(rows, total=total, page=query.page, limit=query.limit)
    return CalendarCombinedSuccessResponse(
        message="Calendar retrieved successfully.",
        data=data,
    )


@router.post(
    "/calendar/notes",
    response_model=CalendarNoteCreateSuccessResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a calendar note",
    description="Creates a new calendar note. Duplicate titles return 409.",
    responses=_ERROR_RESPONSES,
)
def create_calendar_note(
    body: CalendarNoteCreateRequest,
    user: MarketingMemberUser,
    service: Annotated[CalendarNoteService, Depends(get_note_service)],
) -> CalendarNoteCreateSuccessResponse:
    """Create a calendar note."""
    note = service.create_note(body, created_by_id=user.id)
    return CalendarNoteCreateSuccessResponse(
        message="Note created successfully.",
        data=CalendarNoteData.from_note(note),
    )


@router.put(
    "/calendar/notes/{note_id}",
    response_model=CalendarNoteUpdateSuccessResponse,
    status_code=status.HTTP_200_OK,
    summary="Update a calendar note",
    description="Updates an existing note by id.",
    responses=_ERROR_RESPONSES,
)
def update_calendar_note(
    note_id: uuid.UUID,
    body: CalendarNoteUpdateRequest,
    user: MarketingMemberUser,
    service: Annotated[CalendarNoteService, Depends(get_note_service)],
) -> CalendarNoteUpdateSuccessResponse:
    """Update a calendar note."""
    note = service.update_note(note_id, body, actor_user_id=user.id)
    return CalendarNoteUpdateSuccessResponse(
        message="Note updated successfully.",
        data=CalendarNoteData.from_note(note),
    )


@router.delete(
    "/calendar/notes/{note_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a calendar note",
    description="Soft-deletes a note by id.",
    responses=_ERROR_RESPONSES,
)
def delete_calendar_note(
    note_id: uuid.UUID,
    user: MarketingMemberUser,
    service: Annotated[CalendarNoteService, Depends(get_note_service)],
) -> None:
    """Delete a calendar note."""
    service.delete_note(note_id, actor_user_id=user.id)