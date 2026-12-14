"""Marketing Team Member week calendar event routes."""

import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.dependencies.auth import require_role
from app.models.user import User, UserRole
from app.repositories.audit_log_repository import AuditLogRepository
from app.repositories.calendar_event_repository import CalendarEventRepository
from app.schemas.calendar_event import (
    EventCreateRequest,
    EventCreateSuccessResponse,
    EventData,
    EventDetailSuccessResponse,
    EventListData,
    EventListQuery,
    EventListSuccessResponse,
    EventUpdateRequest,
    EventUpdateSuccessResponse,
)
from app.schemas.common import ApiErrorResponse
from app.services.audit_log_service import AuditLogService
from app.services.calendar_event_service import CalendarEventService

router = APIRouter(
    prefix="/marketing-team-member",
    tags=["Marketing Team Member Week Calendar"],
)

MarketingMemberUser = Annotated[User, Depends(require_role(UserRole.MARKETING_TEAM_MEMBER))]

_ERROR_RESPONSES: dict[int, dict] = {
    400: {"model": ApiErrorResponse, "description": "Invalid datetime or date range."},
    401: {"model": ApiErrorResponse, "description": "Missing or invalid credentials."},
    403: {"model": ApiErrorResponse, "description": "Forbidden for non marketing-team-member."},
    404: {"model": ApiErrorResponse, "description": "Event not found."},
    409: {"model": ApiErrorResponse, "description": "Duplicate event title."},
    422: {"model": ApiErrorResponse, "description": "Request validation failed."},
    500: {"model": ApiErrorResponse, "description": "Unexpected server error."},
}


def get_calendar_event_service(db: Annotated[Session, Depends(get_db)]) -> CalendarEventService:
    """Provide a calendar event service for the request."""
    return CalendarEventService(
        CalendarEventRepository(db),
        audit_log_service=AuditLogService(AuditLogRepository(db)),
    )


def get_event_list_query(
    start_date: str | None = Query(
        default=None,
        description="Filter events overlapping this range start (YYYY-MM-DD or ISO 8601).",
        examples=["2023-09-01T00:00:00Z"],
    ),
    end_date: str | None = Query(
        default=None,
        description=(
            "Filter events overlapping this range end (YYYY-MM-DD or ISO 8601). "
            "A date-only value includes the whole day."
        ),
        examples=["2023-09-07T23:59:59Z"],
    ),
    search: str | None = Query(
        default=None,
        max_length=100,
        description="Search title, description, or campaign code (max 100 characters).",
    ),
    page: int = Query(1, ge=1, description="Page number (1-based)."),
    limit: int = Query(20, ge=1, le=100, description="Page size (max 100)."),
    sort: Literal["start_date", "title", "created_at", "end_date"] = Query(
        "start_date",
        description="Allow-listed sort field.",
    ),
) -> EventListQuery:
    """Parse list query parameters."""
    return EventListQuery(
        start_date=start_date,
        end_date=end_date,
        search=search,
        page=page,
        limit=limit,
        sort=sort,
    )


@router.get(
    "/events",
    response_model=EventListSuccessResponse,
    status_code=status.HTTP_200_OK,
    summary="List week calendar events",
    description=(
        "Returns paginated active calendar events for the week view. "
        "Optional `start_date` and `end_date` filter events that overlap the range. "
        "Requires marketing-team-member authentication."
    ),
    responses=_ERROR_RESPONSES,
)
def list_events(
    _user: MarketingMemberUser,
    service: Annotated[CalendarEventService, Depends(get_calendar_event_service)],
    query: Annotated[EventListQuery, Depends(get_event_list_query)],
) -> EventListSuccessResponse:
    """List calendar events with filters and pagination."""
    rows, total = service.list_events(query)
    data = EventListData.from_page(rows, total=total, page=query.page, limit=query.limit)
    return EventListSuccessResponse(
        message="Events retrieved successfully.",
        data=data,
    )


@router.get(
    "/events/{event_id}",
    response_model=EventDetailSuccessResponse,
    status_code=status.HTTP_200_OK,
    summary="Get a calendar event",
    description="Returns one active calendar event by id. Requires marketing-team-member auth.",
    responses=_ERROR_RESPONSES,
)
def get_event(
    event_id: uuid.UUID,
    _user: MarketingMemberUser,
    service: Annotated[CalendarEventService, Depends(get_calendar_event_service)],
) -> EventDetailSuccessResponse:
    """Retrieve a single calendar event."""
    event = service.get_event(event_id)
    return EventDetailSuccessResponse(
        message="Event retrieved successfully.",
        data=EventData.from_event(event),
    )


@router.post(
    "/events",
    response_model=EventCreateSuccessResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a calendar event",
    description=(
        "Creates a new week calendar event. Duplicate active titles return 409. "
        "Requires marketing-team-member authentication."
    ),
    responses=_ERROR_RESPONSES,
)
def create_event(
    body: EventCreateRequest,
    user: MarketingMemberUser,
    service: Annotated[CalendarEventService, Depends(get_calendar_event_service)],
) -> EventCreateSuccessResponse:
    """Create a new calendar event."""
    event = service.create_event(body, created_by_id=user.id)
    return EventCreateSuccessResponse(
        message="Event created successfully.",
        data=EventData.from_event(event),
    )


@router.put(
    "/events/{event_id}",
    response_model=EventUpdateSuccessResponse,
    status_code=status.HTTP_200_OK,
    summary="Update a calendar event",
    description="Updates an existing event by id. Returns 404 when not found.",
    responses=_ERROR_RESPONSES,
)
def update_event(
    event_id: uuid.UUID,
    body: EventUpdateRequest,
    user: MarketingMemberUser,
    service: Annotated[CalendarEventService, Depends(get_calendar_event_service)],
) -> EventUpdateSuccessResponse:
    """Update a calendar event."""
    event = service.update_event(event_id, body, actor_user_id=user.id)
    return EventUpdateSuccessResponse(
        message="Event updated successfully.",
        data=EventData.from_event(event),
    )


@router.delete(
    "/events/{event_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a calendar event",
    description="Soft-deletes an event by id. Returns 404 when not found.",
    responses=_ERROR_RESPONSES,
)
def delete_event(
    event_id: uuid.UUID,
    user: MarketingMemberUser,
    service: Annotated[CalendarEventService, Depends(get_calendar_event_service)],
) -> None:
    """Delete a calendar event."""
    service.delete_event(event_id, actor_user_id=user.id)