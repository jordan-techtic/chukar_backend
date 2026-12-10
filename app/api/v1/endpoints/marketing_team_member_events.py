"""Marketing team member annual calendar events."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.core.openapi import COMMON_ERROR_RESPONSES
from app.db.session import get_db
from app.dependencies.auth import get_current_user, require_role
from app.models.user import User, UserRole
from app.schemas.marketing_event import (
    MarketingEventCreateRequest,
    MarketingEventCreateSuccessResponse,
    MarketingEventDetailSuccessResponse,
    MarketingEventListSuccessResponse,
    MarketingEventUpdateRequest,
    MarketingEventUpdateSuccessResponse,
)
from app.schemas.pagination import PaginationDep
from app.services.marketing_event_service import MarketingEventService

router = APIRouter(
    prefix="/marketing-team-member",
    tags=["Marketing Team Member — Annual Calendar Events"],
)


def get_marketing_event_service(
    db: Annotated[Session, Depends(get_db)],
) -> MarketingEventService:
    """Provide marketing event service."""
    return MarketingEventService.from_session(db)


@router.get(
    "/events",
    status_code=status.HTTP_200_OK,
    operation_id="listMarketingEvents",
    summary="List marketing events",
    description=(
        "Returns paginated active marketing events for the annual calendar. "
        "Supports `search`, `page`, `limit`, and `sort` (start_date, -start_date, "
        "title, -title, created_at, -created_at). Any authenticated user may read."
    ),
    response_model=MarketingEventListSuccessResponse,
    responses=COMMON_ERROR_RESPONSES,
)
def list_marketing_events(
    pagination: PaginationDep,
    user: Annotated[User, Depends(get_current_user)],
    service: Annotated[MarketingEventService, Depends(get_marketing_event_service)],
    search: str | None = Query(default=None, description="Search title, description, or campaign code."),
    sort: str = Query(
        default="start_date",
        description="Sort field; prefix with - for descending.",
        examples=["start_date", "-title"],
    ),
) -> MarketingEventListSuccessResponse:
    """List events for the calendar grid."""
    _ = user
    data = service.list_events(search=search, sort=sort, pagination=pagination)
    return MarketingEventListSuccessResponse(data=data)


@router.get(
    "/events/{event_id}",
    status_code=status.HTTP_200_OK,
    operation_id="getMarketingEvent",
    summary="Get marketing event details",
    description="Returns a single marketing event by id. Requires authentication. Returns 404 when missing.",
    response_model=MarketingEventDetailSuccessResponse,
    responses=COMMON_ERROR_RESPONSES,
)
def get_marketing_event(
    event_id: uuid.UUID,
    user: Annotated[User, Depends(get_current_user)],
    service: Annotated[MarketingEventService, Depends(get_marketing_event_service)],
) -> MarketingEventDetailSuccessResponse:
    """Retrieve one event for detail views."""
    _ = user
    data = service.get(event_id)
    return MarketingEventDetailSuccessResponse(data=data)


@router.post(
    "/events",
    status_code=status.HTTP_201_CREATED,
    operation_id="createMarketingEvent",
    summary="Create a marketing event",
    description=(
        "Creates a marketing event with validated dates and optional cost, email, "
        "address, and link. Triggers SendGrid notification (when configured) and "
        "Google Analytics tracking. Requires marketing-team-member role."
    ),
    response_model=MarketingEventCreateSuccessResponse,
    responses=COMMON_ERROR_RESPONSES,
)
def create_marketing_event(
    body: MarketingEventCreateRequest,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(require_role(UserRole.marketing_team_member))],
    service: Annotated[MarketingEventService, Depends(get_marketing_event_service)],
) -> MarketingEventCreateSuccessResponse:
    """Create a calendar event."""
    _ = user
    created = service.create(body)
    db.commit()
    return MarketingEventCreateSuccessResponse(data=created)


@router.put(
    "/events/{event_id}",
    status_code=status.HTTP_200_OK,
    operation_id="updateMarketingEvent",
    summary="Update a marketing event",
    description="Updates one or more fields on an existing event. Requires marketing-team-member role.",
    response_model=MarketingEventUpdateSuccessResponse,
    responses=COMMON_ERROR_RESPONSES,
)
def update_marketing_event(
    event_id: uuid.UUID,
    body: MarketingEventUpdateRequest,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(require_role(UserRole.marketing_team_member))],
    service: Annotated[MarketingEventService, Depends(get_marketing_event_service)],
) -> MarketingEventUpdateSuccessResponse:
    """Update an event."""
    _ = user
    updated = service.update(event_id, body)
    db.commit()
    return MarketingEventUpdateSuccessResponse(data=updated)


@router.delete(
    "/events/{event_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="deleteMarketingEvent",
    summary="Delete a marketing event",
    description="Soft-deletes an event by id. Requires marketing-team-member role.",
    responses=COMMON_ERROR_RESPONSES,
)
def delete_marketing_event(
    event_id: uuid.UUID,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(require_role(UserRole.marketing_team_member))],
    service: Annotated[MarketingEventService, Depends(get_marketing_event_service)],
) -> Response:
    """Delete an event."""
    _ = user
    service.delete(event_id)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)