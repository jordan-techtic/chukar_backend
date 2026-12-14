"""Marketing Team Member monthly calendar notes routes."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.dependencies.auth import require_role
from app.models.user import User, UserRole
from app.repositories.audit_log_repository import AuditLogRepository
from app.repositories.calendar_note_repository import CalendarNoteRepository
from app.repositories.user_repository import UserRepository
from app.schemas.calendar_note import (
    MarketingNoteCreateRequest,
    MarketingNoteCreateSuccessResponse,
    MarketingNoteListData,
    MarketingNoteListQuery,
    MarketingNoteListSuccessResponse,
    MarketingNoteUpdateRequest,
    MarketingNoteUpdateSuccessResponse,
)
from app.schemas.common import ApiErrorResponse
from app.services.audit_log_service import AuditLogService
from app.services.calendar_note_service import CalendarNoteService

router = APIRouter(
    prefix="/marketing-team-member",
    tags=["Marketing Team Member Notes"],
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
    """Provide a calendar note service with author resolution."""
    return CalendarNoteService(
        CalendarNoteRepository(db),
        UserRepository(db),
        audit_log_service=AuditLogService(AuditLogRepository(db)),
    )


def get_note_list_query(
    search: str | None = Query(
        default=None,
        max_length=100,
        description="Search note titles and descriptions (max 100 characters).",
    ),
    page: int = Query(1, ge=1, description="Page number (1-based)."),
    limit: int = Query(20, ge=1, le=100, description="Page size (max 100)."),
) -> MarketingNoteListQuery:
    """Parse note list query parameters."""
    return MarketingNoteListQuery(search=search, page=page, limit=limit)


@router.get(
    "/notes",
    response_model=MarketingNoteListSuccessResponse,
    status_code=status.HTTP_200_OK,
    summary="List marketing calendar notes",
    description=(
        "Returns paginated active notes for the monthly calendar notes screen. "
        "Supports `search`, `page`, and `limit`. Requires marketing-team-member authentication."
    ),
    responses=_ERROR_RESPONSES,
)
def list_notes(
    _user: MarketingMemberUser,
    service: Annotated[CalendarNoteService, Depends(get_note_service)],
    query: Annotated[MarketingNoteListQuery, Depends(get_note_list_query)],
) -> MarketingNoteListSuccessResponse:
    """List notes with pagination and optional search."""
    rows, total = service.list_marketing_notes(query)
    data = MarketingNoteListData.from_page(
        rows,
        total=total,
        page=query.page,
        limit=query.limit,
    )
    return MarketingNoteListSuccessResponse(
        message="Notes retrieved successfully.",
        data=data,
    )


@router.post(
    "/notes",
    response_model=MarketingNoteCreateSuccessResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a marketing calendar note",
    description=(
        "Creates a note with title and description for the monthly calendar notes screen. "
        "Duplicate titles return 409."
    ),
    responses=_ERROR_RESPONSES,
)
def create_note(
    body: MarketingNoteCreateRequest,
    user: MarketingMemberUser,
    service: Annotated[CalendarNoteService, Depends(get_note_service)],
) -> MarketingNoteCreateSuccessResponse:
    """Create a new note."""
    data = service.create_marketing_note(body, created_by_id=user.id)
    return MarketingNoteCreateSuccessResponse(
        message="Note created successfully.",
        data=data,
    )


@router.put(
    "/notes/{note_id}",
    response_model=MarketingNoteUpdateSuccessResponse,
    status_code=status.HTTP_200_OK,
    summary="Update a marketing calendar note",
    description="Updates an existing note by id. Returns 404 when not found.",
    responses=_ERROR_RESPONSES,
)
def update_note(
    note_id: uuid.UUID,
    body: MarketingNoteUpdateRequest,
    user: MarketingMemberUser,
    service: Annotated[CalendarNoteService, Depends(get_note_service)],
) -> MarketingNoteUpdateSuccessResponse:
    """Update a note."""
    data = service.update_marketing_note(note_id, body, actor_user_id=user.id)
    return MarketingNoteUpdateSuccessResponse(
        message="Note updated successfully.",
        data=data,
    )


@router.delete(
    "/notes/{note_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a marketing calendar note",
    description="Soft-deletes a note by id. Returns 404 when not found.",
    responses=_ERROR_RESPONSES,
)
def delete_note(
    note_id: uuid.UUID,
    user: MarketingMemberUser,
    service: Annotated[CalendarNoteService, Depends(get_note_service)],
) -> None:
    """Delete a note."""
    service.delete_note(note_id, actor_user_id=user.id)