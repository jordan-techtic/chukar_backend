"""ISO-8601 datetime parsing helpers."""

from datetime import datetime, timezone

from app.exceptions.domain import BadRequestError


def parse_iso_datetime(value: str, *, field_name: str) -> datetime:
    """
    Parse an ISO-8601 datetime string (accepts Z suffix).

    Raises:
        BadRequestError: When the value is not a valid datetime.
    """
    normalized = value.strip()
    if normalized.endswith("Z"):
        normalized = f"{normalized[:-1]}+00:00"
    try:
        parsed = datetime.fromisoformat(normalized)
    except ValueError as exc:
        raise BadRequestError(
            message=f"{field_name} must be a valid ISO 8601 datetime.",
            code="INVALID_DATETIME",
        ) from exc
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def format_iso_datetime(value: datetime) -> str:
    """Format a datetime as UTC ISO-8601 with Z suffix."""
    as_utc = value.astimezone(timezone.utc)
    return as_utc.strftime("%Y-%m-%dT%H:%M:%SZ")