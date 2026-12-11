"""User ORM model for authentication and profile."""

import enum

from sqlalchemy import Boolean, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class UserRole(enum.StrEnum):
    """Application roles."""

    MARKETING_TEAM_MEMBER = "marketing-team-member"
    OTHER = "other"


class User(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Persistent user account."""

    __tablename__ = "users"

    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    username: Mapped[str | None] = mapped_column(String(64), unique=True, nullable=True)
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

    @property
    def user_role(self) -> UserRole:
        """Return role as enum when value is recognized."""
        try:
            return UserRole(self.role)
        except ValueError:
            return UserRole.OTHER