"""Helpers for marketing calendar date_range display strings."""

import re
from datetime import UTC, date, datetime

_MONTHS: dict[str, int] = {
    "jan": 1,
    "feb": 2,
    "mar": 3,
    "apr": 4,
    "may": 5,
    "jun": 6,
    "jul": 7,
    "aug": 8,
    "sep": 9,
    "oct": 10,
    "nov": 11,
    "dec": 12,
}


def validate_date_range_format(date_range: str) -> str:
    """
    Validate a human-readable date range label.

    Accepts strings like ``Sep 1 - 30`` or ``Sep 1 - 13``.

    Raises:
        ValueError: When the string is empty or unrecognizable.
    """
    normalized = date_range.strip()
    if not normalized:
        raise ValueError("date_range is required.")
    if re.match(r"^[A-Za-z]{3}\s+\d{1,2}\s*-\s*\d{1,2}$", normalized):
        return normalized
    if re.match(r"^\d{4}-\d{2}-\d{2}$", normalized):
        return normalized
    if " - " in normalized and len(normalized) <= 120:
        return normalized
    raise ValueError(
        "date_range must be a valid display range (e.g. 'Sep 1 - 30').",
    )


def derive_sort_end_date(date_range: str) -> date:
    """Derive a calendar end date from a date_range label for sorting and indexing."""
    normalized = validate_date_range_format(date_range)
    iso_match = re.match(r"^(\d{4})-(\d{2})-(\d{2})$", normalized)
    if iso_match:
        year, month, day = map(int, iso_match.groups())
        return date(year, month, day)

    match = re.match(r"^([A-Za-z]{3})\s+\d{1,2}\s*-\s*(\d{1,2})$", normalized)
    if match:
        month_token = match.group(1).lower()
        day_end = int(match.group(2))
        month = _MONTHS.get(month_token[:3])
        if month is None:
            raise ValueError("Unrecognized month in date_range.")
        year = datetime.now(tz=UTC).year
        return date(year, month, day_end)

    return datetime.now(tz=UTC).date()