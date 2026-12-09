"""Date and datetime parsing helpers."""

from datetime import UTC, date, datetime


def parse_iso_date(value: str) -> date:
    """
    Parse an ISO 8601 calendar date (YYYY-MM-DD).

    Raises:
        ValueError: When the format is invalid.
    """
    return date.fromisoformat(value.strip())


def parse_iso_datetime(value: str) -> datetime:
    """
    Parse an ISO 8601 datetime (including trailing Z for UTC).

    Raises:
        ValueError: When the format is invalid.
    """
    normalized = value.strip()
    if normalized.endswith("Z"):
        normalized = normalized[:-1] + "+00:00"
    parsed = datetime.fromisoformat(normalized)
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=UTC)
    return parsed


def format_iso_datetime(value: datetime) -> str:
    """Format a datetime as ISO 8601 with Z suffix for UTC."""
    if value.tzinfo is None:
        value = value.replace(tzinfo=UTC)
    utc = value.astimezone(UTC)
    return utc.strftime("%Y-%m-%dT%H:%M:%SZ")