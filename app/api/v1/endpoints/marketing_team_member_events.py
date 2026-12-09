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
from app.core.openapi import COMMON_ERROR_RESPONSES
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
    operation_id="listWeekCalendarEvents",
    summary="List week-calendar events",
    description=(
        "Returns paginated active week-calendar events, optionally filtered by ISO 8601 "
        "`start_date` / `end_date` range. Requires Bearer JWT (marketing-team-member)."
    ),
    responses={
        200: {"description": "Events returned (may be empty)."},
        401: COMMON_ERROR_RESPONSES[401],
        403: COMMON_ERROR_RESPONSES[403],
        422: COMMON_ERROR_RESPONSES[422],
        500: COMMON_ERROR_RESPONSES[500],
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
    operation_id="createWeekCalendarEvent",
    summary="Create a calendar event",
    description=(
        "Creates a week-calendar event with title, ISO 8601 start/end datetimes, and optional "
        "description. Overlapping duplicates may return 409 depending on service rules."
    ),
    responses={
        201: {"description": "Event created."},
        401: COMMON_ERROR_RESPONSES[401],
        403: COMMON_ERROR_RESPONSES[403],
        409: COMMON_ERROR_RESPONSES[409],
        422: COMMON_ERROR_RESPONSES[422],
        500: COMMON_ERROR_RESPONSES[500],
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
    operation_id="updateWeekCalendarEvent",
    summary="Update a calendar event",
    description="Partially updates an event by id; at least one field is required in the body.",
    responses={
        200: {"description": "Event updated."},
        401: COMMON_ERROR_RESPONSES[401],
        403: COMMON_ERROR_RESPONSES[403],
        404: COMMON_ERROR_RESPONSES[404],
        409: COMMON_ERROR_RESPONSES[409],
        422: COMMON_ERROR_RESPONSES[422],
        500: COMMON_ERROR_RESPONSES[500],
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
    operation_id="deleteWeekCalendarEvent",
    summary="Delete a calendar event",
    description="Soft-deletes an event by id (204, empty body).",
    responses={
        204: {"description": "Event deleted."},
        401: COMMON_ERROR_RESPONSES[401],
        403: COMMON_ERROR_RESPONSES[403],
        404: COMMON_ERROR_RESPONSES[404],
        500: COMMON_ERROR_RESPONSES[500],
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