"""Company holiday model for marketing holiday management."""

from __future__ import annotations

from datetime import date

from sqlalchemy import Boolean, Date, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin, UUIDPrimaryKeyMixin


class CompanyHoliday(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Company-wide holiday observance."""

    __tablename__ = "company_holidays"

    holiday_name: Mapped[str] = mapped_column(String(100), nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    company: Mapped[str] = mapped_column(String(255), nullable=False, default="Chukar Cherries")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)