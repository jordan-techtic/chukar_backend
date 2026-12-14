"""Saved advance filter preset for the marketing week calendar."""

import uuid

from sqlalchemy import Boolean, ForeignKey, Index, String, Text, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class MarketingCalendarFilter(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Per-user saved category/type filter combination for the calendar."""

    __tablename__ = "marketing_calendar_filters"
    __table_args__ = (
        # One ACTIVE preset per (user, fingerprint); soft-deleted presets may be re-saved.
        Index(
            "uq_marketing_calendar_filters_user_fingerprint_active",
            "user_id",
            "fingerprint",
            unique=True,
            postgresql_where=text("is_active"),
            sqlite_where=text("is_active"),
        ),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    category_ids: Mapped[str] = mapped_column(Text, nullable=False)
    type_ids: Mapped[str] = mapped_column(Text, nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)