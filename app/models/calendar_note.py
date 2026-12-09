"""Marketing calendar note model."""

from sqlalchemy import Boolean, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class CalendarNote(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Sticky note shown on the marketing calendar."""

    __tablename__ = "calendar_notes"
    __table_args__ = (UniqueConstraint("title", name="uq_calendar_notes_title"),)

    title: Mapped[str] = mapped_column(String(120), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)