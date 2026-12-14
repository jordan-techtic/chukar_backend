"""
Filter-range parsing that treats date-only bounds as whole days.

Python 3.11+ ``datetime.fromisoformat("2026-09-30")`` returns midnight, so a date-only
``end_date`` parsed as a datetime silently drops everything after 00:00 on the last day.
These helpers detect date-only values *first* and turn ``end_date=YYYY-MM-DD`` into an
exclusive bound ``< (date + 1 day) 00:00 UTC``.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta

from app.utils.datetime_parse import parse_iso_datetime

_DATE_ONLY = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def is_date_only(value: str) -> bool:
    """True for ``YYYY-MM-DD`` (no time component)."""
    return bool(_DATE_ONLY.match(value.strip()))


@dataclass(frozen=True)
class DateTimeBounds:
    """A parsed filter range. ``end`` is exclusive when ``end_exclusive`` is True."""

    start: datetime | None = None
    end: datetime | None = None
    end_exclusive: bool = False

    def end_condition(self, column):  # type: ignore[no-untyped-def]
        """SQLAlchemy condition ``column < end`` or ``column <= end``."""
        return column < self.end if self.end_exclusive else column <= self.end


def parse_start_bound(value: str) -> datetime:
    """Parse a range start; date-only means 00:00 UTC that day. Raises ValueError."""
    if is_date_only(value):
        return datetime.combine(date.fromisoformat(value.strip()), time.min, tzinfo=UTC)
    return parse_iso_datetime(value)


def parse_end_bound(value: str) -> tuple[datetime, bool]:
    """
    Parse a range end. Returns ``(bound, exclusive)``.

    Date-only -> ``(next day 00:00 UTC, True)``; datetime -> ``(value, False)``.
    Raises ValueError.
    """
    if is_date_only(value):
        next_day = date.fromisoformat(value.strip()) + timedelta(days=1)
        return datetime.combine(next_day, time.min, tzinfo=UTC), True
    return parse_iso_datetime(value), False


def parse_datetime_bounds(start_raw: str | None, end_raw: str | None) -> DateTimeBounds:
    """Parse optional start/end strings into :class:`DateTimeBounds`. Raises ValueError."""
    start = parse_start_bound(start_raw) if start_raw else None
    end: datetime | None = None
    exclusive = False
    if end_raw:
        end, exclusive = parse_end_bound(end_raw)
    return DateTimeBounds(start=start, end=end, end_exclusive=exclusive)


def bound_to_date(value: str) -> date:
    """Calendar date (UTC) of a date-only or datetime bound, for DATE columns."""
    if is_date_only(value):
        return date.fromisoformat(value.strip())
    return parse_iso_datetime(value).astimezone(UTC).date()


def validate_bounds_order(bounds: DateTimeBounds) -> None:
    """Raise ValueError when the range is empty (end before start)."""
    if bounds.start is None or bounds.end is None:
        return
    if bounds.end_exclusive and bounds.end <= bounds.start:
        raise ValueError("end_date must be on or after start_date.")
    if not bounds.end_exclusive and bounds.end < bounds.start:
        raise ValueError("end_date must be on or after start_date.")
