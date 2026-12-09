"""Marketing team member calendar aggregate routes (events + notes)."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, Response
from sqlalchemy.orm import Session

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
    summary="Retrieve calendar events with filters",
    description=(
        "Returns paginated active calendar events with optional search and date-range filters."
    ),
    responses={
        200: {"description": "Calendar events returned."},
        401: {"description": "Unauthenticated."},
        403: {"description": "Forbidden."},
        422: {"description": "Invalid query parameters."},
        500: {"description": "Server error."},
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
    summary="Create a calendar note",
    responses={
        201: {"description": "Note created."},
        401: {"description": "Unauthenticated."},
        403: {"description": "Forbidden."},
        409: {"description": "Duplicate note title."},
        422: {"description": "Validation error."},
        500: {"description": "Server error."},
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
    summary="Update a calendar note",
    responses={
        200: {"description": "Note updated."},
        401: {"description": "Unauthenticated."},
        403: {"description": "Forbidden."},
        404: {"description": "Note not found."},
        409: {"description": "Duplicate title."},
        422: {"description": "Validation error."},
        500: {"description": "Server error."},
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
    summary="Delete a calendar note",
    responses={
        204: {"description": "Note deleted."},
        401: {"description": "Unauthenticated."},
        403: {"description": "Forbidden."},
        404: {"description": "Note not found."},
        500: {"description": "Server error."},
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