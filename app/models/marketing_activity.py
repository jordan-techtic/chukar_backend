"""Marketing activity model for manage-activity screen."""

from __future__ import annotations

from sqlalchemy import Boolean, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class MarketingActivity(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Planned marketing activity (blog, email, SMS, social)."""

    __tablename__ = "marketing_activities"

    activity_name: Mapped[str] = mapped_column(String(120), nullable=False)
    activity_type: Mapped[str] = mapped_column(String(50), nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    campaign_code: Mapped[str | None] = mapped_column(String(50), nullable=True)
    notification_email: Mapped[str | None] = mapped_column(String(320), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
