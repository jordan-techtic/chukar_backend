"""Marketing team member week-calendar event routes."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, Response
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.dependencies.auth import require_role
from app.models.user import User, UserRole
from app.repositories.calendar_event_repository import CalendarEventRepository
from app.schemas.calendar_event import (
    EventCreateRequest,
    EventCreateSuccessResponse,
    EventListSuccessResponse,
    EventUpdateRequest,
    EventUpdateSuccessResponse,
)
from app.schemas.pagination import PaginationParams
from app.services.calendar_event_service import CalendarEventService

router = APIRouter(
    prefix="/marketing-team-member",
    tags=["Marketing Team Member — Week Calendar Events"],
)

marketing_team_member_user = require_role(UserRole.MARKETING_TEAM_MEMBER.value)


def get_event_service(db: Annotated[Session, Depends(get_db)]) -> CalendarEventService:
    """Provide calendar event service."""
    return CalendarEventService(CalendarEventRepository(db))


@router.get(
    "/events",
    response_model=EventListSuccessResponse,
    summary="List week-calendar events",
    description="Returns paginated active events, optionally filtered by start/end datetime range.",
    responses={
        200: {"description": "Events returned (may be empty)."},
        401: {"description": "Unauthenticated."},
        403: {"description": "Forbidden."},
        422: {"description": "Invalid query parameters."},
        500: {"description": "Server error."},
    },
)
def list_events(
    _user: Annotated[User, Depends(marketing_team_member_user)],
    service: Annotated[CalendarEventService, Depends(get_event_service)],
    start_date: Annotated[str | None, Query(description="Range start (ISO 8601).")] = None,
    end_date: Annotated[str | None, Query(description="Range end (ISO 8601).")] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> EventListSuccessResponse:
    """List calendar events for the week view."""
    pagination = PaginationParams(page=page, limit=limit)
    data = service.list_events(
        search=None,
        start_date=start_date,
        end_date=end_date,
        pagination=pagination,
    )
    return EventListSuccessResponse(message="Events retrieved successfully.", data=data)


@router.post(
    "/events",
    response_model=EventCreateSuccessResponse,
    status_code=201,
    summary="Create a calendar event",
    responses={
        201: {"description": "Event created."},
        401: {"description": "Unauthenticated."},
        403: {"description": "Forbidden."},
        409: {"description": "Duplicate event."},
        422: {"description": "Validation error."},
        500: {"description": "Server error."},
    },
)
def create_event(
    body: EventCreateRequest,
    _user: Annotated[User, Depends(marketing_team_member_user)],
    service: Annotated[CalendarEventService, Depends(get_event_service)],
) -> EventCreateSuccessResponse:
    """Create a new week-calendar event."""
    created = service.create_event(body)
    return EventCreateSuccessResponse(message="Event created successfully.", data=created)


@router.put(
    "/events/{event_id}",
    response_model=EventUpdateSuccessResponse,
    summary="Update a calendar event",
    responses={
        200: {"description": "Event updated."},
        401: {"description": "Unauthenticated."},
        403: {"description": "Forbidden."},
        404: {"description": "Event not found."},
        409: {"description": "Duplicate event."},
        422: {"description": "Validation error."},
        500: {"description": "Server error."},
    },
)
def update_event(
    event_id: Annotated[uuid.UUID, Path(description="Event UUID.")],
    body: EventUpdateRequest,
    _user: Annotated[User, Depends(marketing_team_member_user)],
    service: Annotated[CalendarEventService, Depends(get_event_service)],
) -> EventUpdateSuccessResponse:
    """Update an existing calendar event."""
    updated = service.update_event(event_id, body)
    return EventUpdateSuccessResponse(message="Event updated successfully.", data=updated)


@router.delete(
    "/events/{event_id}",
    status_code=204,
    summary="Delete a calendar event",
    responses={
        204: {"description": "Event deleted."},
        401: {"description": "Unauthenticated."},
        403: {"description": "Forbidden."},
        404: {"description": "Event not found."},
        500: {"description": "Server error."},
    },
)
def delete_event(
    event_id: Annotated[uuid.UUID, Path(description="Event UUID.")],
    _user: Annotated[User, Depends(marketing_team_member_user)],
    service: Annotated[CalendarEventService, Depends(get_event_service)],
) -> Response:
    """Soft-delete a calendar event."""
    service.delete_event(event_id)
    return Response(status_code=204)