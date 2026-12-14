"""Marketing Team Member social post routes."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.dependencies.auth import require_role
from app.models.user import User, UserRole
from app.repositories.audit_log_repository import AuditLogRepository
from app.repositories.social_post_repository import SocialPostRepository
from app.schemas.common import ApiErrorResponse
from app.schemas.social_post import (
    SocialPostCreateRequest,
    SocialPostCreateSuccessResponse,
    SocialPostData,
    SocialPostDetailSuccessResponse,
    SocialPostUpdateRequest,
    SocialPostUpdateSuccessResponse,
)
from app.services.audit_log_service import AuditLogService
from app.services.social_post_service import SocialPostService

router = APIRouter(
    prefix="/marketing-team-member",
    tags=["Marketing Team Member Social Posts"],
)

MarketingMemberUser = Annotated[User, Depends(require_role(UserRole.MARKETING_TEAM_MEMBER))]

_ERROR_RESPONSES: dict[int, dict] = {
    401: {"model": ApiErrorResponse, "description": "Missing or invalid credentials."},
    403: {"model": ApiErrorResponse, "description": "Forbidden for non marketing-team-member."},
    404: {"model": ApiErrorResponse, "description": "Social post not found."},
    422: {"model": ApiErrorResponse, "description": "Request validation failed."},
    500: {"model": ApiErrorResponse, "description": "Unexpected server error."},
}


def get_social_post_service(db: Annotated[Session, Depends(get_db)]) -> SocialPostService:
    """Provide a social post service for the request."""
    return SocialPostService(
        SocialPostRepository(db),
        audit_log_service=AuditLogService(AuditLogRepository(db)),
    )


@router.get(
    "/social-posts/{post_id}",
    response_model=SocialPostDetailSuccessResponse,
    status_code=status.HTTP_200_OK,
    summary="Get social post details",
    description=(
        "Retrieves a single social post by id for the social post-detail modal. "
        "Requires marketing-team-member authentication."
    ),
    responses=_ERROR_RESPONSES,
)
def get_social_post(
    post_id: uuid.UUID,
    _user: MarketingMemberUser,
    service: Annotated[SocialPostService, Depends(get_social_post_service)],
) -> SocialPostDetailSuccessResponse:
    """Return social post details."""
    post = service.get_post(post_id)
    return SocialPostDetailSuccessResponse(
        message="Social post retrieved successfully.",
        data=SocialPostData.from_post(post),
    )


@router.post(
    "/social-posts",
    response_model=SocialPostCreateSuccessResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a social post",
    description=(
        "Creates a new social post with title, content, event date, and optional image URL. "
        "Requires marketing-team-member authentication."
    ),
    responses=_ERROR_RESPONSES,
)
def create_social_post(
    body: SocialPostCreateRequest,
    user: MarketingMemberUser,
    service: Annotated[SocialPostService, Depends(get_social_post_service)],
) -> SocialPostCreateSuccessResponse:
    """Create a social post."""
    post = service.create_post(body, created_by_id=user.id)
    return SocialPostCreateSuccessResponse(
        message="Social post created successfully.",
        data=SocialPostData.from_post(post),
    )


@router.put(
    "/social-posts/{post_id}",
    response_model=SocialPostUpdateSuccessResponse,
    status_code=status.HTTP_200_OK,
    summary="Update a social post",
    description="Updates an existing social post by id. Returns 404 when not found.",
    responses=_ERROR_RESPONSES,
)
def update_social_post(
    post_id: uuid.UUID,
    body: SocialPostUpdateRequest,
    user: MarketingMemberUser,
    service: Annotated[SocialPostService, Depends(get_social_post_service)],
) -> SocialPostUpdateSuccessResponse:
    """Update a social post."""
    post = service.update_post(post_id, body, actor_user_id=user.id)
    return SocialPostUpdateSuccessResponse(
        message="Social post updated successfully.",
        data=SocialPostData.from_post(post),
    )


@router.delete(
    "/social-posts/{post_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a social post",
    description="Soft-deletes a social post by id. Returns 404 when not found.",
    responses=_ERROR_RESPONSES,
)
def delete_social_post(
    post_id: uuid.UUID,
    user: MarketingMemberUser,
    service: Annotated[SocialPostService, Depends(get_social_post_service)],
) -> None:
    """Delete a social post."""
    service.delete_post(post_id, actor_user_id=user.id)