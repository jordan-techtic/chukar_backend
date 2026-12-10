"""Configurable marketing activity type catalog (Create Activity Type screen)."""

from __future__ import annotations

from sqlalchemy import Boolean, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class ActivityTypeCatalog(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """User-defined activity type with display metadata."""

    __tablename__ = "activity_type_catalog"
    __table_args__ = (UniqueConstraint("activity_name", name="uq_activity_type_catalog_activity_name"),)

    activity_name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    email_subject_or_audience_notes: Mapped[str | None] = mapped_column(String(255), nullable=True)
    color: Mapped[str] = mapped_column(String(7), nullable=False)
    category: Mapped[str | None] = mapped_column(String(100), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)