"""Marketing activity type ORM model."""

from sqlalchemy import Boolean, Index, String, Text, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class ActivityType(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Configurable activity type for the marketing calendar."""

    __tablename__ = "activity_types"
    # Names are unique among ACTIVE rows only: soft-deleted rows must not block re-creation.
    __table_args__ = (
        Index(
            "uq_activity_types_activity_name_active",
            "activity_name",
            unique=True,
            postgresql_where=text("is_active"),
            sqlite_where=text("is_active"),
        ),
    )

    activity_name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    email_subject_or_audience_notes: Mapped[str | None] = mapped_column(String(255), nullable=True)
    color: Mapped[str] = mapped_column(String(7), nullable=False)
    category: Mapped[str | None] = mapped_column(String(100), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)