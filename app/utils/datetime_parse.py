"""ISO 8601 datetime parsing helpers."""

from __future__ import annotations

import datetime


def parse_iso8601_datetime(value: str) -> datetime.datetime:
    """Parse an ISO 8601 datetime string to a timezone-aware datetime.

    Args:
        value: ISO 8601 date or datetime string.

    Raises:
        ValueError: When the string cannot be parsed.
    """
    normalized = value.strip()
    if normalized.endswith("Z"):
        normalized = normalized[:-1] + "+00:00"
    parsed = datetime.datetime.fromisoformat(normalized)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=datetime.UTC)
    return parsed


def parse_iso8601_date(value: str) -> datetime.date:
    """Parse an ISO 8601 date string (``YYYY-MM-DD`` or full datetime)."""
    normalized = value.strip()
    if "T" in normalized or normalized.endswith("Z"):
        return parse_iso8601_datetime(normalized).date()
    return datetime.date.fromisoformat(normalized)


def format_iso8601_date(d: datetime.date) -> str:
    """Format a date as ``YYYY-MM-DD``."""
    return d.isoformat()


def format_iso8601_z(dt: datetime.datetime) -> str:
    """Format a datetime as UTC with ``Z`` suffix."""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=datetime.UTC)
    utc = dt.astimezone(datetime.UTC)
    return utc.replace(microsecond=0).isoformat().replace("+00:00", "Z")