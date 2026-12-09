"""Marketing calendar activity model."""

from datetime import date

from sqlalchemy import Boolean, Date, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class Activity(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Marketing activity planned on the calendar."""

    __tablename__ = "activities"
    __table_args__ = (
        UniqueConstraint("event_title", name="uq_activities_event_title"),
        UniqueConstraint("activity_name", "end_date", name="uq_activities_name_end_date"),
    )

    name: Mapped[str] = mapped_column(String(120), nullable=False)
    date_range: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    activity_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    event_title: Mapped[str | None] = mapped_column(String(100), nullable=True)
    event_subtitle: Mapped[str | None] = mapped_column(String(100), nullable=True)
    activity_type: Mapped[str | None] = mapped_column(String(64), nullable=True)
    end_date: Mapped[date | None] = mapped_column(Date, nullable=True)