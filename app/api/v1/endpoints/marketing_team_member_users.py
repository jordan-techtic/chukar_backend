"""Marketing team member user management routes."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.openapi import COMMON_ERROR_RESPONSES
from app.db.session import get_db
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.schemas.marketing_user import (
    ManagedUserListSuccessResponse,
    UserInviteRequest,
    UserInviteSuccessResponse,
)
from app.schemas.pagination import PaginationDep
from app.services.marketing_user_service import MarketingUserService

router = APIRouter(
    prefix="/marketing-team-member",
    tags=["Marketing Team Member — Users"],
)


def get_marketing_user_service(
    db: Annotated[Session, Depends(get_db)],
) -> MarketingUserService:
    return MarketingUserService.from_session(db)


@router.get(
    "/users",
    status_code=status.HTTP_200_OK,
    operation_id="listMarketingUsers",
    summary="List team users",
    description=(
        "Returns paginated users with email, display role, status, and last active time. "
        "Optional `search` matches email or name. Requires Bearer JWT."
    ),
    response_model=ManagedUserListSuccessResponse,
    responses=COMMON_ERROR_RESPONSES,
)
def list_marketing_users(
    pagination: PaginationDep,
    user: Annotated[User, Depends(get_current_user)],
    service: Annotated[MarketingUserService, Depends(get_marketing_user_service)],
    search: str | None = Query(default=None, description="Search by email or user name."),
) -> ManagedUserListSuccessResponse:
    _ = user
    data = service.list_users(search=search, pagination=pagination)
    return ManagedUserListSuccessResponse(data=data)


@router.post(
    "/users",
    status_code=status.HTTP_201_CREATED,
    operation_id="inviteMarketingUser",
    summary="Invite a new user",
    description=(
        "Creates an invited user with email and Admin/User role. "
        "Sends invitation email via SendGrid when configured. Returns 409 for duplicate email."
    ),
    response_model=UserInviteSuccessResponse,
    responses=COMMON_ERROR_RESPONSES,
)
def invite_marketing_user(
    body: UserInviteRequest,
    db: Annotated[Session, Depends(get_db)],
    user: Annotated[User, Depends(get_current_user)],
    service: Annotated[MarketingUserService, Depends(get_marketing_user_service)],
) -> UserInviteSuccessResponse:
    _ = user
    created = service.invite_user(body)
    db.commit()
    return UserInviteSuccessResponse(data=created)