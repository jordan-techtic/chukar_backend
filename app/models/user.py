"""User ORM model for authentication and profile, plus single-use invite tokens."""

import enum
import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class UserRole(enum.StrEnum):
    """Application roles."""

    MARKETING_TEAM_MEMBER = "marketing-team-member"
    OTHER = "other"


class UserStatus(enum.StrEnum):
    """Derived account status shown on manage-users."""

    ACTIVE = "active"
    INVITED = "invited"
    INACTIVE = "inactive"


class User(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Persistent user account.

    Emails are stored lowercase; uniqueness is enforced on ``lower(email)``.
    """

    __tablename__ = "users"

    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    # Unique index ix_users_username (as created by the initial migration).
    username: Mapped[str | None] = mapped_column(String(64), unique=True, index=True, nullable=True)
    first_name: Mapped[str] = mapped_column(String(50), nullable=False)
    last_name: Mapped[str] = mapped_column(String(50), nullable=False)
    phone_number: Mapped[str | None] = mapped_column(String(32), nullable=True)
    bio: Mapped[str | None] = mapped_column(Text, nullable=True)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        default=UserRole.MARKETING_TEAM_MEMBER.value,
    )
    management_role: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="User",
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    # Bumped on password change / deactivation; JWTs carrying an older value are rejected.
    token_version: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    # Last successful login or token refresh (drives "last active" on manage-users).
    last_login_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    # Set when the account was created through an invite; cleared state = accepted.
    invited_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    invite_accepted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    @property
    def user_role(self) -> UserRole:
        """Return role as enum when value is recognized."""
        try:
            return UserRole(self.role)
        except ValueError:
            return UserRole.OTHER

    @property
    def is_pending_invite(self) -> bool:
        """True while an invited account has not accepted its invite yet."""
        return (
            not self.is_active
            and self.invited_at is not None
            and self.invite_accepted_at is None
        )

    @property
    def status(self) -> UserStatus:
        """Account status: active, invited (pending acceptance) or inactive."""
        if self.is_active:
            return UserStatus.ACTIVE
        if self.is_pending_invite:
            return UserStatus.INVITED
        return UserStatus.INACTIVE


# Case-insensitive uniqueness (functional index; works on PostgreSQL and SQLite).
Index("uq_users_email_lower", func.lower(User.email), unique=True)


class UserInvite(Base, UUIDPrimaryKeyMixin):
    """Single-use invite token. Only a SHA-256 hash of the token is stored."""

    __tablename__ = "user_invites"
    __table_args__ = (UniqueConstraint("token_hash", name="uq_user_invites_token_hash"),)

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    token_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    invited_by_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
