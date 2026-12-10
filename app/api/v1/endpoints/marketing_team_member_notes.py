"""Marketing team member monthly calendar notes routes."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.core.openapi import COMMON_ERROR_RESPONSES
from app.db.session import get_db
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.schemas.calendar_note import (
    NoteCreateRequest,
    NoteCreateSuccessResponse,
    NoteListSuccessResponse,
    NoteUpdateRequest,
    NoteUpdateSuccessResponse,
)
from app.schemas.pagination import PaginationDep
from app.services.calendar_note_service import CalendarNoteService

router = APIRouter(
    prefix="/marketing-team-member",
    tags=["Marketing Team Member — Monthly Calendar Notes"],
)


def get_calendar_note_service(
    db: Annotated[Session, Depends(get_db)],
) -> CalendarNoteService:
    """Provide a calendar note service for the request."""
    return CalendarNoteService.from_session(db)


@router.get(
    "/notes",
    status_code=status.HTTP_200_OK,
    operation_id="listMarketingCalendarNotes",
    summary="List marketing calendar notes",
    description=(
        "Returns paginated active notes for the monthly calendar with optional "
        "`search` across title and description. Requires Bearer JWT."
    ),
    response_model=NoteListSuccessResponse,
    responses=COMMON_ERROR_RESPONSES,
)
def list_marketing_calendar_notes(
    pagination: PaginationDep,
    user: Annotated[User, Depends(get_current_user)],
    service: Annotated[CalendarNoteService, Depends(get_calendar_note_service)],
    search: str | None = Query(default=None, description="Search title or description."),
) -> NoteListSuccessResponse:
    """List notes with pagination and optional search."""
    _ = user
    data = service.list_notes(search=search, pagination=pagination)
    return NoteListSuccessResponse(data=data)


@router.post(
    "/notes",
    status_code=status.HTTP_201_CREATED,
    operation_id="createMarketingCalendarNote",
    summary="Create a calendar note",
    description="Creates a monthly calendar note with title and description. Requires Bearer JWT.",
    response_model=NoteCreateSuccessResponse,
    responses=COMMON_ERROR_RESPONSES,
)
def create_marketing_calendar_note(
    body: NoteCreateRequest,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
    service: Annotated[CalendarNoteService, Depends(get_calendar_note_service)],
) -> NoteCreateSuccessResponse:
    """Create a new calendar note."""
    created = service.create(body, author=user)
    db.commit()
    return NoteCreateSuccessResponse(data=created)


@router.put(
    "/notes/{note_id}",
    status_code=status.HTTP_200_OK,
    operation_id="updateMarketingCalendarNote",
    summary="Update a calendar note",
    description="Updates title and/or description on an existing note. Returns 404 when missing.",
    response_model=NoteUpdateSuccessResponse,
    responses=COMMON_ERROR_RESPONSES,
)
def update_marketing_calendar_note(
    note_id: uuid.UUID,
    body: NoteUpdateRequest,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
    service: Annotated[CalendarNoteService, Depends(get_calendar_note_service)],
) -> NoteUpdateSuccessResponse:
    """Update an existing calendar note."""
    _ = user
    updated = service.update(note_id, body)
    db.commit()
    return NoteUpdateSuccessResponse(data=updated)


@router.delete(
    "/notes/{note_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="deleteMarketingCalendarNote",
    summary="Delete a calendar note",
    description="Soft-deletes a calendar note by id (empty 204 body).",
    responses=COMMON_ERROR_RESPONSES,
)
def delete_marketing_calendar_note(
    note_id: uuid.UUID,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
    service: Annotated[CalendarNoteService, Depends(get_calendar_note_service)],
) -> Response:
    """Delete a calendar note."""
    _ = user
    service.delete(note_id)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)