"""Login, token refresh and invite acceptance."""

import uuid
from datetime import UTC, datetime

from jose import JWTError

from app.core.config import Settings, get_settings
from app.core.security import (
    REFRESH_TOKEN_TYPE,
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_invite_token,
    hash_password,
    validate_password_strength,
    verify_password,
    verify_password_dummy,
)
from app.exceptions.domain import BadRequestError, UnauthorizedError
from app.models.user import User
from app.repositories.user_repository import UserInviteRepository, UserRepository
from app.schemas.auth import TokenPairData

INVALID_CREDENTIALS_MESSAGE = "Invalid email or password."


def utcnow() -> datetime:
    """Timezone-aware now (patchable in tests)."""
    return datetime.now(UTC)


def as_aware(value: datetime) -> datetime:
    """SQLite returns naive datetimes; treat them as UTC."""
    return value if value.tzinfo is not None else value.replace(tzinfo=UTC)


class AuthService:
    """Authentication use cases for local JWT auth."""

    def __init__(
        self,
        user_repository: UserRepository,
        invite_repository: UserInviteRepository | None = None,
        settings: Settings | None = None,
    ) -> None:
        self._users = user_repository
        self._invites = invite_repository or UserInviteRepository(user_repository.session)
        self._settings = settings or get_settings()

    def issue_tokens(self, user: User) -> TokenPairData:
        """Issue an access/refresh pair bound to the user's current token_version."""
        subject = str(user.id)
        return TokenPairData(
            access_token=create_access_token(
                subject, settings=self._settings, token_version=user.token_version
            ),
            refresh_token=create_refresh_token(
                subject, settings=self._settings, token_version=user.token_version
            ),
            token_type="bearer",
            expires_in=self._settings.access_token_expire_minutes * 60,
        )

    def login(self, email: str, password: str) -> TokenPairData:
        """Verify credentials. Unknown email, wrong password, inactive or invited -> same 401."""
        user = self._users.get_by_email(email)
        if user is None:
            verify_password_dummy()
            raise UnauthorizedError(INVALID_CREDENTIALS_MESSAGE, code="INVALID_CREDENTIALS")
        password_ok = verify_password(password, user.hashed_password)
        if not password_ok or not user.is_active:
            raise UnauthorizedError(INVALID_CREDENTIALS_MESSAGE, code="INVALID_CREDENTIALS")
        user.last_login_at = utcnow()
        self._users.save(user)
        return self.issue_tokens(user)

    def refresh(self, refresh_token: str) -> TokenPairData:
        """Exchange a valid refresh token for a new pair (stateless; revoked via token_version)."""
        invalid = UnauthorizedError("Invalid refresh token.", code="INVALID_REFRESH_TOKEN")
        try:
            payload = decode_token(refresh_token, settings=self._settings)
        except JWTError as exc:
            raise invalid from exc
        if payload.get("type") != REFRESH_TOKEN_TYPE:
            raise invalid
        version = payload.get("ver")
        if not isinstance(version, int) or isinstance(version, bool):
            raise invalid
        try:
            user_id = uuid.UUID(str(payload.get("sub")))
        except ValueError as exc:
            raise invalid from exc
        user = self._users.get_by_id(user_id)
        if user is None or not user.is_active or user.token_version != version:
            raise invalid
        user.last_login_at = utcnow()
        self._users.save(user)
        return self.issue_tokens(user)

    def accept_invite(self, token: str, password: str, confirm_password: str) -> TokenPairData:
        """Set the invited user's password, activate the account and consume the token."""
        invite = self._invites.get_by_token_hash(hash_invite_token(token))
        invalid = BadRequestError(
            "Invite link is invalid or has already been used.",
            code="INVITE_TOKEN_INVALID",
        )
        if invite is None or invite.used_at is not None or invite.revoked_at is not None:
            raise invalid
        now = utcnow()
        if as_aware(invite.expires_at) <= now:
            raise BadRequestError(
                "Invite link has expired. Ask an admin to resend the invite.",
                code="INVITE_TOKEN_EXPIRED",
            )
        user = self._users.get_by_id(invite.user_id)
        if user is None or not user.is_pending_invite:
            raise invalid

        if password != confirm_password:
            raise BadRequestError(
                "Password and confirm password do not match.",
                code="PASSWORD_MISMATCH",
                fields={"confirm_password": "Passwords do not match."},
            )
        validate_password_strength(password, field="password")

        # Atomically claim the token so two concurrent requests cannot both succeed.
        if not self._invites.mark_used(invite.id, now=now):
            raise invalid
        user.hashed_password = hash_password(password)
        user.is_active = True
        user.invite_accepted_at = now
        user.last_login_at = now
        user.token_version = (user.token_version or 0) + 1
        self._users.save(user)  # commits token consumption + activation together
        return self.issue_tokens(user)
