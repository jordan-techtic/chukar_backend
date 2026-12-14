"""Marketing activity ORM model."""

import uuid
from datetime import date

from sqlalchemy import Boolean, Date, ForeignKey, Index, String, Text, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class Activity(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Marketing calendar activity created via the create-activity-popup flow."""

    __tablename__ = "activities"
    # Uniqueness applies to ACTIVE rows only: soft-deleted rows must not block re-creation.
    __table_args__ = (
        Index(
            "uq_activities_name_end_date_active",
            "activity_name",
            "end_date",
            unique=True,
            postgresql_where=text("is_active"),
            sqlite_where=text("is_active"),
        ),
        Index(
            "uq_activities_event_title_end_date_active",
            "event_title",
            "end_date",
            unique=True,
            postgresql_where=text("is_active"),
            sqlite_where=text("is_active"),
        ),
        Index(
            "uq_activities_campaign_code_active",
            "campaign_code",
            unique=True,
            postgresql_where=text("is_active AND campaign_code IS NOT NULL"),
            sqlite_where=text("is_active AND campaign_code IS NOT NULL"),
        ),
    )

    activity_name: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    date_range: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    event_title: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    event_subtitle: Mapped[str] = mapped_column(String(100), nullable=False, default="")
    activity_type: Mapped[str] = mapped_column(String(64), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    scheduled_date: Mapped[date | None] = mapped_column(Date, nullable=True, index=True)
    campaign_code: Mapped[str | None] = mapped_column(String(50), nullable=True, index=True)
    created_by_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)