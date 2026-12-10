"""Marketing team member social post detail routes."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from app.core.openapi import COMMON_ERROR_RESPONSES
from app.db.session import get_db
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.schemas.social_post import (
    SocialPostCreateRequest,
    SocialPostCreateSuccessResponse,
    SocialPostDetailSuccessResponse,
    SocialPostUpdateRequest,
    SocialPostUpdateSuccessResponse,
)
from app.services.social_post_service import SocialPostService

router = APIRouter(
    prefix="/marketing-team-member",
    tags=["Marketing Team Member — Social Posts"],
)


def get_social_post_service(
    db: Annotated[Session, Depends(get_db)],
) -> SocialPostService:
    """Provide a social post service for the request."""
    return SocialPostService.from_session(db)


@router.get(
    "/social-posts/{post_id}",
    status_code=status.HTTP_200_OK,
    operation_id="getMarketingSocialPost",
    summary="Retrieve social post details",
    description=(
        "Returns title, content, event date, and optional image URL for a social post "
        "used in the Social Post Detail modal. Requires Bearer JWT authentication."
    ),
    response_model=SocialPostDetailSuccessResponse,
    responses=COMMON_ERROR_RESPONSES,
)
def get_marketing_social_post(
    post_id: uuid.UUID,
    user: Annotated[User, Depends(get_current_user)],
    service: Annotated[SocialPostService, Depends(get_social_post_service)],
) -> SocialPostDetailSuccessResponse:
    """Retrieve a single social post by id."""
    _ = user
    data = service.get(post_id)
    return SocialPostDetailSuccessResponse(data=data)


@router.post(
    "/social-posts",
    status_code=status.HTTP_201_CREATED,
    operation_id="createMarketingSocialPost",
    summary="Create a social post",
    description=(
        "Creates a social post with title, content, ISO 8601 event_date, and optional "
        "image_url. Requires Bearer JWT authentication."
    ),
    response_model=SocialPostCreateSuccessResponse,
    responses=COMMON_ERROR_RESPONSES,
)
def create_marketing_social_post(
    body: SocialPostCreateRequest,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
    service: Annotated[SocialPostService, Depends(get_social_post_service)],
) -> SocialPostCreateSuccessResponse:
    """Create a new social post."""
    _ = user
    created = service.create(body)
    db.commit()
    return SocialPostCreateSuccessResponse(data=created)


@router.put(
    "/social-posts/{post_id}",
    status_code=status.HTTP_200_OK,
    operation_id="updateMarketingSocialPost",
    summary="Update a social post",
    description=(
        "Replaces title, content, event_date, and image_url on an existing social post. "
        "Returns 404 when the post is missing or inactive. Requires Bearer JWT."
    ),
    response_model=SocialPostUpdateSuccessResponse,
    responses=COMMON_ERROR_RESPONSES,
)
def update_marketing_social_post(
    post_id: uuid.UUID,
    body: SocialPostUpdateRequest,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
    service: Annotated[SocialPostService, Depends(get_social_post_service)],
) -> SocialPostUpdateSuccessResponse:
    """Update an existing social post."""
    _ = user
    updated = service.update(post_id, body)
    db.commit()
    return SocialPostUpdateSuccessResponse(data=updated)


@router.delete(
    "/social-posts/{post_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="deleteMarketingSocialPost",
    summary="Delete a social post",
    description="Soft-deletes a social post by id (empty 204 body). Requires Bearer JWT.",
    responses=COMMON_ERROR_RESPONSES,
)
def delete_marketing_social_post(
    post_id: uuid.UUID,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
    service: Annotated[SocialPostService, Depends(get_social_post_service)],
) -> Response:
    """Delete a social post."""
    _ = user
    service.delete(post_id)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)