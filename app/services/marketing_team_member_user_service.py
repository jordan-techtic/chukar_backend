"""Manage-users business logic for marketing team members."""

import secrets

from app.clients.sendgrid_client import SendGridClient
from app.core.security import hash_password
from app.exceptions.domain import ConflictError
from app.models.user import User, UserRole
from app.repositories.user_repository import UserRepository
from app.schemas.marketing_team_member_user import UserInviteRequest
from app.schemas.pagination import PaginationParams


class MarketingTeamMemberUserService:
    """Use cases for listing and inviting users."""

    def __init__(
        self,
        user_repository: UserRepository,
        sendgrid_client: SendGridClient | None = None,
    ) -> None:
        self._users = user_repository
        self._sendgrid = sendgrid_client or SendGridClient()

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

    def invite_user(self, payload: UserInviteRequest) -> User:
        """Invite a new user by email."""
        email = str(payload.email).lower()
        if self._users.get_by_email(email):
            raise ConflictError(
                "A user with this email already exists.",
                code="EMAIL_ALREADY_EXISTS",
            )

        local_part = email.split("@", 1)[0]
        first_name = local_part.replace(".", " ").replace("_", " ").title()[:50] or "Invited"
        last_name = "User"

        app_role = (
            UserRole.MARKETING_TEAM_MEMBER.value
            if payload.role == "Admin"
            else UserRole.OTHER.value
        )

        user = User(
            email=email,
            first_name=first_name,
            last_name=last_name,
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
        return created