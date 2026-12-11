"""Marketing Team Member manage-users routes."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.dependencies.auth import require_role
from app.models.user import User, UserRole
from app.repositories.audit_log_repository import AuditLogRepository
from app.repositories.user_repository import UserRepository
from app.schemas.common import ApiErrorResponse
from app.schemas.marketing_team_member_user import (
    InvitedUserData,
    ManagedUserListData,
    ManagedUserListSuccessResponse,
    UserInviteRequest,
    UserInviteSuccessResponse,
)
from app.schemas.pagination import PaginationParams
from app.services.audit_log_service import AuditLogService
from app.services.marketing_team_member_user_service import MarketingTeamMemberUserService

router = APIRouter(
    prefix="/marketing-team-member",
    tags=["Marketing Team Member Users"],
)

MarketingMemberUser = Annotated[User, Depends(require_role(UserRole.MARKETING_TEAM_MEMBER))]

_LIST_USERS_ERROR_RESPONSES: dict[int, dict] = {
    401: {"model": ApiErrorResponse, "description": "Missing or invalid credentials."},
    403: {"model": ApiErrorResponse, "description": "Forbidden for non marketing-team-member."},
    422: {"model": ApiErrorResponse, "description": "Invalid pagination query (page/limit)."},
    500: {"model": ApiErrorResponse, "description": "Unexpected server error."},
}

_INVITE_ERROR_RESPONSES: dict[int, dict] = {
    400: {"model": ApiErrorResponse, "description": "Invalid request parameters."},
    401: {"model": ApiErrorResponse, "description": "Missing or invalid credentials."},
    403: {"model": ApiErrorResponse, "description": "Forbidden for non marketing-team-member."},
    409: {"model": ApiErrorResponse, "description": "Duplicate email (`EMAIL_ALREADY_EXISTS`)."},
    422: {"model": ApiErrorResponse, "description": "Validation failed (names, email, phone, terms_accepted)."},
    500: {"model": ApiErrorResponse, "description": "Unexpected server error."},
}


def get_user_management_service(
    db: Annotated[Session, Depends(get_db)],
) -> MarketingTeamMemberUserService:
    """Provide manage-users service for the request."""
    user_repo = UserRepository(db)
    return MarketingTeamMemberUserService(
        user_repo,
        audit_log_service=AuditLogService(AuditLogRepository(db), user_repo),
    )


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
        "timestamp. Supports optional `search` on email or name. "
        "Requires the `marketing-team-member` role."
    ),
    responses=_LIST_USERS_ERROR_RESPONSES,
)
def list_users(
    _user: MarketingMemberUser,
    service: Annotated[MarketingTeamMemberUserService, Depends(get_user_management_service)],
    pagination: Annotated[PaginationParams, Depends(get_pagination)],
    search: str | None = Query(
        default=None,
        description="Search users by email or name.",
        examples=["john.doe@company.com"],
    ),
) -> ManagedUserListSuccessResponse:
    """List users for the invite-user modal."""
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
    "/invite",
    response_model=UserInviteSuccessResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Invite a user",
    description=(
        "Invites a new team member with first name, last name, email, optional phone "
        "number, role, and bio. `terms_accepted` must be true. Duplicate emails return "
        "409. Figma fields `unrecognized_field` and `unrecognized_fields` are accepted "
        "and ignored. Requires the `marketing-team-member` role. Invitation email is "
        "sent via SendGrid when configured."
    ),
    responses=_INVITE_ERROR_RESPONSES,
)
def invite_user(
    body: UserInviteRequest,
    user: MarketingMemberUser,
    service: Annotated[MarketingTeamMemberUserService, Depends(get_user_management_service)],
) -> UserInviteSuccessResponse:
    """Invite a new user for the Marketing Team Member module."""
    created = service.invite_user(body, actor_user_id=user.id)
    return UserInviteSuccessResponse(
        message="User invited successfully.",
        data=InvitedUserData.from_user(created),
    )