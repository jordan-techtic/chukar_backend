"""Marketing team member calendar aggregate routes (events + notes)."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, Response
from sqlalchemy.orm import Session

from app.core.openapi import COMMON_ERROR_RESPONSES
from app.db.session import get_db
from app.dependencies.auth import require_role
from app.models.user import User, UserRole
from app.repositories.calendar_event_repository import CalendarEventRepository
from app.repositories.calendar_note_repository import CalendarNoteRepository
from app.schemas.calendar_event import EventListSuccessResponse
from app.schemas.calendar_note import (
    NoteCreateRequest,
    NoteCreateSuccessResponse,
    NoteUpdateRequest,
    NoteUpdateSuccessResponse,
)
from app.schemas.pagination import PaginationParams
from app.services.calendar_event_service import CalendarEventService
from app.services.calendar_note_service import CalendarNoteService

router = APIRouter(
    prefix="/marketing-team-member",
    tags=["Marketing Team Member — Calendar"],
)

marketing_team_member_user = require_role(UserRole.MARKETING_TEAM_MEMBER.value)


def get_event_service(db: Annotated[Session, Depends(get_db)]) -> CalendarEventService:
    """Provide calendar event service."""
    return CalendarEventService(CalendarEventRepository(db))


def get_note_service(db: Annotated[Session, Depends(get_db)]) -> CalendarNoteService:
    """Provide calendar note service."""
    return CalendarNoteService(CalendarNoteRepository(db))


@router.get(
    "/calendar",
    response_model=EventListSuccessResponse,
    operation_id="getMarketingCalendar",
    summary="Retrieve calendar events with filters",
    description=(
        "Returns paginated active calendar events for the week-calendar screen with optional "
        "`search`, `start_date`, and `end_date` filters (ISO 8601)."
    ),
    responses={
        200: {"description": "Calendar events returned."},
        401: COMMON_ERROR_RESPONSES[401],
        403: COMMON_ERROR_RESPONSES[403],
        422: COMMON_ERROR_RESPONSES[422],
        500: COMMON_ERROR_RESPONSES[500],
    },
)
def get_calendar(
    _user: Annotated[User, Depends(marketing_team_member_user)],
    service: Annotated[CalendarEventService, Depends(get_event_service)],
    search: Annotated[str | None, Query(description="Search title or description.")] = None,
    start_date: Annotated[str | None, Query(description="Range start (ISO 8601).")] = None,
    end_date: Annotated[str | None, Query(description="Range end (ISO 8601).")] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> EventListSuccessResponse:
    """List calendar events for the week-calendar-default screen."""
    pagination = PaginationParams(page=page, limit=limit)
    data = service.list_events(
        search=search,
        start_date=start_date,
        end_date=end_date,
        pagination=pagination,
    )
    return EventListSuccessResponse(message="Calendar retrieved successfully.", data=data)


@router.post(
    "/calendar/notes",
    response_model=NoteCreateSuccessResponse,
    status_code=201,
    operation_id="createCalendarNote",
    summary="Create a calendar note",
    description="Creates a calendar note linked to the marketing calendar (title and body).",
    responses={
        201: {"description": "Note created."},
        401: COMMON_ERROR_RESPONSES[401],
        403: COMMON_ERROR_RESPONSES[403],
        409: COMMON_ERROR_RESPONSES[409],
        422: COMMON_ERROR_RESPONSES[422],
        500: COMMON_ERROR_RESPONSES[500],
    },
)
def create_note(
    body: NoteCreateRequest,
    _user: Annotated[User, Depends(marketing_team_member_user)],
    service: Annotated[CalendarNoteService, Depends(get_note_service)],
) -> NoteCreateSuccessResponse:
    """Create a calendar note."""
    created = service.create_note(body)
    return NoteCreateSuccessResponse(message="Note created successfully.", data=created)


@router.put(
    "/calendar/notes/{note_id}",
    response_model=NoteUpdateSuccessResponse,
    operation_id="updateCalendarNote",
    summary="Update a calendar note",
    description="Updates a calendar note by id; returns 404 when the note is missing.",
    responses={
        200: {"description": "Note updated."},
        401: COMMON_ERROR_RESPONSES[401],
        403: COMMON_ERROR_RESPONSES[403],
        404: COMMON_ERROR_RESPONSES[404],
        409: COMMON_ERROR_RESPONSES[409],
        422: COMMON_ERROR_RESPONSES[422],
        500: COMMON_ERROR_RESPONSES[500],
    },
)
def update_note(
    note_id: Annotated[uuid.UUID, Path(description="Note UUID.")],
    body: NoteUpdateRequest,
    _user: Annotated[User, Depends(marketing_team_member_user)],
    service: Annotated[CalendarNoteService, Depends(get_note_service)],
) -> NoteUpdateSuccessResponse:
    """Update a calendar note."""
    updated = service.update_note(note_id, body)
    return NoteUpdateSuccessResponse(message="Note updated successfully.", data=updated)


@router.delete(
    "/calendar/notes/{note_id}",
    status_code=204,
    operation_id="deleteCalendarNote",
    summary="Delete a calendar note",
    description="Soft-deletes a calendar note by id (204, empty body).",
    responses={
        204: {"description": "Note deleted."},
        401: COMMON_ERROR_RESPONSES[401],
        403: COMMON_ERROR_RESPONSES[403],
        404: COMMON_ERROR_RESPONSES[404],
        500: COMMON_ERROR_RESPONSES[500],
    },
)
def delete_note(
    note_id: Annotated[uuid.UUID, Path(description="Note UUID.")],
    _user: Annotated[User, Depends(marketing_team_member_user)],
    service: Annotated[CalendarNoteService, Depends(get_note_service)],
) -> Response:
    """Soft-delete a calendar note."""
    service.delete_note(note_id)
    return Response(status_code=204)