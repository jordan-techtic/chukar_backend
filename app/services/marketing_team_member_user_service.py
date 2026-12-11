"""Manage-users business logic for marketing team members."""

import secrets
import uuid

from app.clients.sendgrid_client import SendGridClient
from app.core.security import hash_password
from app.exceptions.domain import ConflictError
from app.models.user import User, UserRole
from app.repositories.user_repository import UserRepository
from app.schemas.marketing_team_member_user import UserInviteRequest
from app.schemas.pagination import PaginationParams
from app.services.audit_log_service import AuditLogService


class MarketingTeamMemberUserService:
    """Use cases for listing and inviting users."""

    def __init__(
        self,
        user_repository: UserRepository,
        sendgrid_client: SendGridClient | None = None,
        audit_log_service: AuditLogService | None = None,
    ) -> None:
        self._users = user_repository
        self._sendgrid = sendgrid_client or SendGridClient()
        self._audit_logs = audit_log_service

    def list_users(
        self,
        *,
        search: str | None,
        pagination: PaginationParams,
    ) -> tuple[list[User], int]:
        """List users with optional email search."""
        return self._users.list_users(
            search=search,
            offset=pagination.offset,
            limit=pagination.limit,
        )

    def invite_user(
        self,
        payload: UserInviteRequest,
        *,
        actor_user_id: uuid.UUID | None = None,
    ) -> User:
        """Invite a new user with profile details and send notification email."""
        email = str(payload.email).lower()
        if self._users.get_by_email(email):
            raise ConflictError(
                "A user with this email already exists.",
                code="EMAIL_ALREADY_EXISTS",
            )

        app_role = (
            UserRole.MARKETING_TEAM_MEMBER.value
            if payload.role == "Admin"
            else UserRole.OTHER.value
        )

        user = User(
            email=email,
            first_name=payload.first_name,
            last_name=payload.last_name,
            phone_number=payload.phone_number,
            bio=payload.bio,
            hashed_password=hash_password(secrets.token_urlsafe(24)),
            role=app_role,
            management_role=payload.role,
            is_active=True,
        )
        created = self._users.create(user)
        try:
            self._sendgrid.send_user_invite_email(
                to_email=email,
                management_role=payload.role,
            )
        except Exception:
            pass
        if self._audit_logs is not None:
            display_name = f"{payload.first_name} {payload.last_name}".strip()
            self._audit_logs.record_safe(
                user_id=actor_user_id,
                action=f"Invited user {display_name}",
                action_type="Create",
                status="SUCCESS",
                system="user-management",
            )
        return created