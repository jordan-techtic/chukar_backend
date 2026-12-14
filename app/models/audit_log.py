"""Audit log ORM model for marketing team member actions."""

import uuid

from sqlalchemy import ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class AuditLog(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Immutable record of a user action within the marketing module."""

    __tablename__ = "audit_logs"
    # Matches migration 20251211_0013 (list endpoint orders/filters by created_at).
    __table_args__ = (Index("ix_audit_logs_created_at", "created_at"),)

    user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    action: Mapped[str] = mapped_column(Text, nullable=False)
    action_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="SUCCESS")
    system: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        default="marketing-calendar",
    )