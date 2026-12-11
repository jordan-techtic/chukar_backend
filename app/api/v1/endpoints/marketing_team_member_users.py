"""Marketing Team Member manage-users routes."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.repositories.user_repository import UserRepository
from app.schemas.common import ApiErrorResponse
from app.schemas.marketing_team_member_user import (
    ManagedUserData,
    ManagedUserListData,
    ManagedUserListSuccessResponse,
    UserInviteRequest,
    UserInviteSuccessResponse,
)
from app.schemas.pagination import PaginationParams
from app.services.marketing_team_member_user_service import MarketingTeamMemberUserService

router = APIRouter(
    prefix="/marketing-team-member",
    tags=["Marketing Team Member Users"],
)

AuthenticatedUser = Annotated[User, Depends(get_current_user)]

_ERROR_RESPONSES: dict[int, dict] = {
    400: {"model": ApiErrorResponse, "description": "Invalid request parameters."},
    401: {"model": ApiErrorResponse, "description": "Missing or invalid credentials."},
    409: {"model": ApiErrorResponse, "description": "Duplicate email address."},
    422: {"model": ApiErrorResponse, "description": "Request validation failed."},
    500: {"model": ApiErrorResponse, "description": "Unexpected server error."},
}


def get_user_management_service(
    db: Annotated[Session, Depends(get_db)],
) -> MarketingTeamMemberUserService:
    """Provide manage-users service for the request."""
    return MarketingTeamMemberUserService(UserRepository(db))


def get_pagination(
    page: int = Query(1, ge=1, description="Page number (1-based)."),
    limit: int = Query(20, ge=1, le=100, description="Page size (max 100)."),
) -> PaginationParams:
    """Parse pagination query parameters."""
    return PaginationParams(page=page, limit=limit)


@router.get(
    "/users",
    response_model=ManagedUserListSuccessResponse,
    status_code=status.HTTP_200_OK,
    summary="List users",
    description=(
        "Returns a paginated list of users with email, role, status, and last active "
        "timestamp. Supports optional `search` on email or name. Requires authentication."
    ),
    responses=_ERROR_RESPONSES,
)
def list_users(
    _user: AuthenticatedUser,
    service: Annotated[MarketingTeamMemberUserService, Depends(get_user_management_service)],
    pagination: Annotated[PaginationParams, Depends(get_pagination)],
    search: str | None = Query(
        default=None,
        description="Search users by email or name.",
        examples=["john.doe@company.com"],
    ),
) -> ManagedUserListSuccessResponse:
    """List users for the manage-users screen."""
    rows, total = service.list_users(search=search, pagination=pagination)
    data = ManagedUserListData.from_page(
        rows,
        total=total,
        page=pagination.page,
        limit=pagination.limit,
    )
    return ManagedUserListSuccessResponse(
        message="Users retrieved successfully.",
        data=data,
    )


@router.post(
    "/users",
    response_model=UserInviteSuccessResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Invite a user",
    description=(
        "Invites a new user by email with an Admin or User management role. "
        "Duplicate emails return 409. Requires authentication."
    ),
    responses=_ERROR_RESPONSES,
)
def invite_user(
    body: UserInviteRequest,
    _user: AuthenticatedUser,
    service: Annotated[MarketingTeamMemberUserService, Depends(get_user_management_service)],
) -> UserInviteSuccessResponse:
    """Invite a new user by email."""
    user = service.invite_user(body)
    return UserInviteSuccessResponse(
        message="User invited successfully.",
        data=ManagedUserData.from_user(user),
    )