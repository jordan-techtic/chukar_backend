"""Marketing Team Member manage-users routes.

Role policy (CF-322 / CF-325): every route in this module requires an authenticated,
active user with the ``marketing-team-member`` application role, which is what the
``Admin`` management role maps to. Users invited with the ``User`` management role get
the ``other`` application role and receive 403 here. Missing/invalid/revoked tokens: 401.
"""

import uuid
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
    CreatedUserData,
    InvitedUserData,
    ManagedUserData,
    ManagedUserListData,
    ManagedUserListSuccessResponse,
    ManagedUserSuccessResponse,
    MessageOnlySuccessResponse,
    UserCreateRequest,
    UserCreateSuccessResponse,
    UserInviteRequest,
    UserInviteSuccessResponse,
    UserUpdateRequest,
)
from app.schemas.pagination import PaginationParams
from app.services.audit_log_service import AuditLogService
from app.services.marketing_team_member_user_service import MarketingTeamMemberUserService

router = APIRouter(
    prefix="/marketing-team-member",
    tags=["Marketing Team Member Users"],
)

# Admin == marketing-team-member application role (see module docstring).
AdminUser = Annotated[User, Depends(require_role(UserRole.MARKETING_TEAM_MEMBER))]
MarketingMemberUser = AdminUser  # backward-compatible alias

_AUTH_ERRORS: dict[int, dict] = {
    401: {"model": ApiErrorResponse, "description": "Missing, invalid or revoked credentials."},
    403: {
        "model": ApiErrorResponse,
        "description": "Forbidden: requires Admin (marketing-team-member).",
    },
    500: {"model": ApiErrorResponse, "description": "Unexpected server error."},
}

_LIST_USERS_ERROR_RESPONSES: dict[int, dict] = {
    **_AUTH_ERRORS,
    422: {"model": ApiErrorResponse, "description": "Invalid pagination query (page/limit)."},
}

_INVITE_ERROR_RESPONSES: dict[int, dict] = {
    **_AUTH_ERRORS,
    400: {"model": ApiErrorResponse, "description": "Invalid request parameters."},
    409: {"model": ApiErrorResponse, "description": "Duplicate email (`EMAIL_ALREADY_EXISTS`)."},
    422: {"model": ApiErrorResponse, "description": "Validation failed."},
}

_USER_ACTION_ERROR_RESPONSES: dict[int, dict] = {
    **_AUTH_ERRORS,
    404: {"model": ApiErrorResponse, "description": "User not found (`USER_NOT_FOUND`)."},
    409: {
        "model": ApiErrorResponse,
        "description": "User has no pending invite (`INVITE_NOT_PENDING`).",
    },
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


UserService = Annotated[MarketingTeamMemberUserService, Depends(get_user_management_service)]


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
        "Returns a paginated list of users with email, role, status "
        "(`active` / `invited` / `inactive`) and `last_active` (last login; null if the "
        "user never logged in). Supports optional `search` on email or name. "
        "Requires Admin (`marketing-team-member` role)."
    ),
    responses=_LIST_USERS_ERROR_RESPONSES,
)
def list_users(
    _user: AdminUser,
    service: UserService,
    pagination: Annotated[PaginationParams, Depends(get_pagination)],
    search: str | None = Query(
        default=None,
        description="Search users by email or name.",
        examples=["john.doe@company.com"],
    ),
) -> ManagedUserListSuccessResponse:
    """List users. Policy: Admin (marketing-team-member) only; others 403."""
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
    response_model=UserCreateSuccessResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Invite a user by email (CF-322)",
    description=(
        "Invites a new user by email with an `Admin` or `User` management role. The user "
        "is created in the `invited` state with a single-use invite link (valid "
        "INVITE_EXPIRE_HOURS) emailed to them; they become `active` after "
        "POST /api/v1/auth/accept-invite. `email_sent` reports whether the email provider "
        "accepted the message (the invite is created either way). Emails are "
        "case-insensitive; duplicates return 409. Requires Admin (`marketing-team-member`)."
    ),
    responses=_INVITE_ERROR_RESPONSES,
)
def create_user(
    body: UserCreateRequest,
    user: AdminUser,
    service: UserService,
) -> UserCreateSuccessResponse:
    """Invite by email + role. Policy: Admin (marketing-team-member) only; others 403."""
    outcome = service.invite_user(body, actor_user_id=user.id)
    return UserCreateSuccessResponse(
        message="User invited successfully.",
        data=CreatedUserData.from_invite(outcome.user, email_sent=outcome.email_sent),
    )


@router.post(
    "/invite",
    response_model=UserInviteSuccessResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Invite a user with profile details (CF-325)",
    description=(
        "Invites a new team member with first name, last name, email, optional phone "
        "number, role, and bio. `terms_accepted` must be true. Same invite flow as "
        "POST /users (invited state, single-use emailed link, `email_sent` flag). "
        "Duplicate emails (case-insensitive) return 409. Figma fields `unrecognized_field` "
        "and `unrecognized_fields` are accepted and ignored. Requires Admin "
        "(`marketing-team-member`)."
    ),
    responses=_INVITE_ERROR_RESPONSES,
)
def invite_user(
    body: UserInviteRequest,
    user: AdminUser,
    service: UserService,
) -> UserInviteSuccessResponse:
    """Invite with full profile. Policy: Admin (marketing-team-member) only; others 403."""
    outcome = service.invite_user(body, actor_user_id=user.id)
    return UserInviteSuccessResponse(
        message="User invited successfully.",
        data=InvitedUserData.from_user(outcome.user, email_sent=outcome.email_sent),
    )


@router.patch(
    "/users/{user_id}",
    response_model=ManagedUserSuccessResponse,
    status_code=status.HTTP_200_OK,
    summary="Update a user's role or activation",
    description=(
        "Change `role` (Admin/User) and/or `is_active`. Deactivation revokes the user's "
        "tokens immediately. Admins cannot deactivate or demote themselves (400 "
        "`CANNOT_MODIFY_SELF`). A pending invitee cannot be activated here (409 "
        "`INVITE_PENDING`). Requires Admin (`marketing-team-member`)."
    ),
    responses={
        **_AUTH_ERRORS,
        400: {"model": ApiErrorResponse, "description": "`CANNOT_MODIFY_SELF`."},
        404: _USER_ACTION_ERROR_RESPONSES[404],
        409: {"model": ApiErrorResponse, "description": "`INVITE_PENDING`."},
        422: {"model": ApiErrorResponse, "description": "Validation failed."},
    },
)
def update_user(
    user_id: uuid.UUID,
    body: UserUpdateRequest,
    actor: AdminUser,
    service: UserService,
) -> ManagedUserSuccessResponse:
    """Update role/activation. Policy: Admin only; never on your own account."""
    updated = service.update_user(user_id, body, actor=actor)
    return ManagedUserSuccessResponse(
        message="User updated successfully.",
        data=ManagedUserData.from_user(updated),
    )


@router.post(
    "/users/{user_id}/invite/resend",
    response_model=UserCreateSuccessResponse,
    status_code=status.HTTP_200_OK,
    summary="Resend an invite",
    description=(
        "Revokes any outstanding invite link for a pending invitee, issues a new one "
        "(fresh expiry) and emails it. Returns `email_sent`. 409 if the user has no "
        "pending invite. Requires Admin (`marketing-team-member`)."
    ),
    responses=_USER_ACTION_ERROR_RESPONSES,
)
def resend_invite(
    user_id: uuid.UUID,
    actor: AdminUser,
    service: UserService,
) -> UserCreateSuccessResponse:
    """Resend invite. Policy: Admin (marketing-team-member) only."""
    outcome = service.resend_invite(user_id, actor_user_id=actor.id)
    return UserCreateSuccessResponse(
        message="Invite resent successfully.",
        data=CreatedUserData.from_invite(outcome.user, email_sent=outcome.email_sent),
    )


@router.delete(
    "/users/{user_id}/invite",
    response_model=MessageOnlySuccessResponse,
    status_code=status.HTTP_200_OK,
    summary="Cancel a pending invite",
    description=(
        "Cancels a pending invite (CF-325 'cancel invite'): the never-activated account "
        "and its invite links are removed, so the email can be invited again. 409 if the "
        "user has no pending invite (use PATCH /users/{id} to deactivate active users). "
        "Requires Admin (`marketing-team-member`)."
    ),
    responses=_USER_ACTION_ERROR_RESPONSES,
)
def cancel_invite(
    user_id: uuid.UUID,
    actor: AdminUser,
    service: UserService,
) -> MessageOnlySuccessResponse:
    """Cancel invite. Policy: Admin (marketing-team-member) only."""
    service.cancel_invite(user_id, actor_user_id=actor.id)
    return MessageOnlySuccessResponse(message="Invite cancelled successfully.", data=None)
