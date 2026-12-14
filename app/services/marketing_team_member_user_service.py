"""Manage-users business logic: list, invite (POST /users and POST /invite), resend,
cancel and admin updates."""

import logging
import uuid
from dataclasses import dataclass
from datetime import timedelta
from urllib.parse import urlencode

from sqlalchemy.exc import IntegrityError

from app.clients.sendgrid_client import SendGridClient
from app.core.config import Settings, get_settings
from app.core.security import generate_invite_token, hash_invite_token, hash_password
from app.exceptions.domain import BadRequestError, ConflictError, NotFoundError
from app.models.user import User, UserInvite, UserRole
from app.repositories.user_repository import (
    UserInviteRepository,
    UserRepository,
    normalize_email,
)
from app.schemas.marketing_team_member_user import (
    UserCreateRequest,
    UserInviteRequest,
    UserUpdateRequest,
)
from app.schemas.pagination import PaginationParams
from app.services.audit_log_service import AuditLogService
from app.services.auth_service import utcnow

logger = logging.getLogger(__name__)

ADMIN_MANAGEMENT_ROLE = "Admin"


@dataclass(frozen=True)
class InviteOutcome:
    """Result of creating or re-sending an invite."""

    user: User
    email_sent: bool


def app_role_for(management_role: str) -> str:
    """Admin -> marketing-team-member (module access); User -> other."""
    if management_role == ADMIN_MANAGEMENT_ROLE:
        return UserRole.MARKETING_TEAM_MEMBER.value
    return UserRole.OTHER.value


class MarketingTeamMemberUserService:
    """Use cases for listing, inviting and administering users."""

    def __init__(
        self,
        user_repository: UserRepository,
        sendgrid_client: SendGridClient | None = None,
        audit_log_service: AuditLogService | None = None,
        invite_repository: UserInviteRepository | None = None,
        settings: Settings | None = None,
    ) -> None:
        self._users = user_repository
        self._sendgrid = sendgrid_client or SendGridClient()
        self._audit_logs = audit_log_service
        self._invites = invite_repository or UserInviteRepository(user_repository.session)
        self._settings = settings or get_settings()

    # --- queries -----------------------------------------------------------------------

    def list_users(
        self,
        *,
        search: str | None,
        pagination: PaginationParams,
    ) -> tuple[list[User], int]:
        """List users with optional email/name search."""
        return self._users.list_users(
            search=search,
            offset=pagination.offset,
            limit=pagination.limit,
        )

    # --- invite ------------------------------------------------------------------------

    def invite_user(
        self,
        payload: UserInviteRequest | UserCreateRequest,
        *,
        actor_user_id: uuid.UUID | None = None,
    ) -> InviteOutcome:
        """Create an invited (inactive) user with a single-use token and email the link.

        Shared by POST /users (email + role) and POST /invite (full profile).
        """
        email = normalize_email(str(payload.email))
        if self._users.get_by_email(email):
            raise self._duplicate_email()

        if isinstance(payload, UserInviteRequest):
            first_name, last_name = payload.first_name, payload.last_name
            phone_number, bio = payload.phone_number, payload.bio
        else:
            first_name, last_name = self._names_from_email(email)
            phone_number = bio = None

        now = utcnow()
        user = User(
            email=email,
            first_name=first_name,
            last_name=last_name,
            phone_number=phone_number,
            bio=bio,
            # Unusable random password; replaced when the invite is accepted.
            hashed_password=hash_password(generate_invite_token()),
            role=app_role_for(payload.role),
            management_role=payload.role,
            is_active=False,
            invited_at=now,
        )
        session = self._users.session
        session.add(user)
        try:
            session.flush()
            token = self._stage_invite(user, actor_user_id=actor_user_id)
            session.commit()
        except IntegrityError as exc:
            session.rollback()
            raise self._duplicate_email() from exc
        session.refresh(user)

        email_sent = self._send_invite_email(user, token)
        self._audit(
            actor_user_id,
            f"Invited user {f'{first_name} {last_name}'.strip()}",
            action_type="Create",
        )
        return InviteOutcome(user=user, email_sent=email_sent)

    def resend_invite(
        self, user_id: uuid.UUID, *, actor_user_id: uuid.UUID | None = None
    ) -> InviteOutcome:
        """Revoke outstanding tokens for a pending invite and send a fresh one."""
        user = self._get_pending_invitee(user_id)
        token = self._stage_invite(user, actor_user_id=actor_user_id)
        self._users.session.commit()
        self._users.session.refresh(user)
        email_sent = self._send_invite_email(user, token)
        self._audit(actor_user_id, f"Resent invite to {user.email}", action_type="Update")
        return InviteOutcome(user=user, email_sent=email_sent)

    def cancel_invite(self, user_id: uuid.UUID, *, actor_user_id: uuid.UUID | None = None) -> None:
        """Cancel a pending invite: removes the never-activated account and its tokens."""
        user = self._get_pending_invitee(user_id)
        email = user.email
        self._users.delete(user)
        self._audit(actor_user_id, f"Cancelled invite for {email}", action_type="Delete")

    # --- admin update ------------------------------------------------------------------

    def update_user(
        self,
        user_id: uuid.UUID,
        payload: UserUpdateRequest,
        *,
        actor: User,
    ) -> User:
        """Change role and/or activation. Admins cannot demote or deactivate themselves."""
        user = self._users.get_by_id(user_id)
        if user is None:
            raise NotFoundError("User not found.", code="USER_NOT_FOUND")

        if user.id == actor.id and (
            payload.is_active is False
            or (payload.role is not None and payload.role != ADMIN_MANAGEMENT_ROLE)
        ):
            raise BadRequestError(
                "You cannot deactivate or demote your own account.",
                code="CANNOT_MODIFY_SELF",
            )

        changes: list[str] = []
        # Compare both columns so legacy rows whose app role drifted get re-synced.
        if payload.role is not None and (
            payload.role != user.management_role or app_role_for(payload.role) != user.role
        ):
            user.management_role = payload.role
            user.role = app_role_for(payload.role)
            changes.append(f"role={payload.role}")

        if payload.is_active is not None and payload.is_active != user.is_active:
            if payload.is_active and user.is_pending_invite:
                raise ConflictError(
                    "This user has not accepted their invite yet; resend the invite instead.",
                    code="INVITE_PENDING",
                )
            user.is_active = payload.is_active
            if not payload.is_active:
                user.token_version = (user.token_version or 0) + 1  # kill outstanding sessions
            changes.append("activated" if payload.is_active else "deactivated")

        if changes:
            user = self._users.save(user)
            self._audit(
                actor.id,
                f"Updated user {user.email}: {', '.join(changes)}",
                action_type="Update",
            )
        return user

    # --- helpers -----------------------------------------------------------------------

    def _get_pending_invitee(self, user_id: uuid.UUID) -> User:
        user = self._users.get_by_id(user_id)
        if user is None:
            raise NotFoundError("User not found.", code="USER_NOT_FOUND")
        if not user.is_pending_invite:
            raise ConflictError(
                "This user has no pending invite.",
                code="INVITE_NOT_PENDING",
            )
        return user

    def _stage_invite(self, user: User, *, actor_user_id: uuid.UUID | None) -> str:
        """Revoke older tokens and stage a new hashed one. Returns the raw token."""
        now = utcnow()
        self._invites.revoke_pending_for_user(user.id, now=now)
        token = generate_invite_token()
        self._invites.add(
            UserInvite(
                user_id=user.id,
                token_hash=hash_invite_token(token),
                expires_at=now + timedelta(hours=self._settings.invite_expire_hours),
                invited_by_id=actor_user_id,
            )
        )
        return token

    def build_invite_url(self, token: str) -> str:
        """Frontend link that collects the password and calls POST /auth/accept-invite."""
        base = self._settings.frontend_base_url.rstrip("/")
        return f"{base}/accept-invite?{urlencode({'token': token})}"

    def _send_invite_email(self, user: User, token: str) -> bool:
        """Send the invite email. Failures are logged and reported, never raised."""
        try:
            result = self._sendgrid.send_user_invite_email(
                to_email=user.email,
                management_role=user.management_role,
                invite_url=self.build_invite_url(token),
            )
        except Exception as exc:  # noqa: BLE001 - invite must still be created
            logger.error(
                "Failed to send invite email for user %s (%s); invite was created, "
                "use resend-invite once email delivery is fixed.",
                user.id,
                type(exc).__name__,
                exc_info=True,
            )
            return False
        if result is not True:
            logger.warning("Invite email for user %s was not accepted for delivery.", user.id)
            return False
        return True

    def _audit(self, actor_user_id: uuid.UUID | None, action: str, *, action_type: str) -> None:
        if self._audit_logs is None:
            return
        self._audit_logs.record_safe(
            user_id=actor_user_id,
            action=action,
            action_type=action_type,
            status="SUCCESS",
            system="user-management",
        )

    @staticmethod
    def _names_from_email(email: str) -> tuple[str, str]:
        local_part = email.split("@", 1)[0]
        first_name = local_part.replace(".", " ").replace("_", " ").title()[:50] or "Invited"
        return first_name, "User"

    @staticmethod
    def _duplicate_email() -> ConflictError:
        return ConflictError(
            "A user with this email already exists.",
            code="EMAIL_ALREADY_EXISTS",
        )
