"""Strict parsing for marketing calendar ``date_range`` display labels.

This module is the single source of truth for ``date_range`` validation: the request
schemas call :func:`validate_date_range_format` (so bad input is a 422 at the edge for
both create and update) and the service calls :func:`derive_sort_end_date` to obtain
the stored ``end_date``.

Accepted grammars (month names are case-insensitive; 3-letter abbreviations, ``Sept``
and full names are accepted; ``-``, en dash or em dash separate the two ends)::

    Sep 1 - 30                  same month, year inferred
    Sep 28 - Oct 3              two months, year inferred
    Dec 28 - Jan 3              crosses New Year: the end rolls into the next year
    Sep 1 - 30, 2026            explicit year on the end (applies to both ends)
    Sep 1, 2026 - Oct 3, 2026   explicit year on either or both ends
    2026-09-01                  single ISO 8601 date
    2026-09-01 - 2026-09-05     ISO 8601 date range

Every day must be a real calendar date and the start must not be after the end
(``Dec 28 - 3`` is rejected: without an end month the range stays in one month).

Year inference when no year is given: the *nearest upcoming* occurrence is used, i.e.
the earliest occurrence that has not ended yet (a range in progress today counts). So on
Dec 14 ``Dec 10 - 20`` stays in the current year, while ``Jan 3 - 5`` and ``Dec 1 - 5``
roll forward to next year. Give an explicit year (or an ISO date) to record a past range.
"""

import re
from dataclasses import dataclass
from datetime import UTC, date, datetime

_MONTHS: dict[str, int] = {
    "jan": 1,
    "january": 1,
    "feb": 2,
    "february": 2,
    "mar": 3,
    "march": 3,
    "apr": 4,
    "april": 4,
    "may": 5,
    "jun": 6,
    "june": 6,
    "jul": 7,
    "july": 7,
    "aug": 8,
    "august": 8,
    "sep": 9,
    "sept": 9,
    "september": 9,
    "oct": 10,
    "october": 10,
    "nov": 11,
    "november": 11,
    "dec": 12,
    "december": 12,
}

_DASH = r"\s*[-–—]\s*"
_YEAR = r"(?:\s*,\s*|\s+)(?P<{name}>\d{{4}})"

_HUMAN_RANGE = re.compile(
    r"^(?P<m1>[A-Za-z]+)\.?\s+(?P<d1>\d{1,2})"
    + "(?:" + _YEAR.format(name="y1") + ")?"
    + _DASH
    + r"(?:(?P<m2>[A-Za-z]+)\.?\s+)?(?P<d2>\d{1,2})"
    + "(?:" + _YEAR.format(name="y2") + ")?$"
)
_ISO_DATE = re.compile(r"^(\d{4}-\d{2}-\d{2})$")
_ISO_RANGE = re.compile(r"^(\d{4}-\d{2}-\d{2})" + _DASH + r"(\d{4}-\d{2}-\d{2})$")

# Search window (in years around today) for ranges without an explicit year. Wide
# enough that Feb 29 always finds a leap year.
_YEAR_WINDOW = range(-4, 5)

_FORMAT_HINT = (
    "date_range must look like 'Sep 1 - 30', 'Sep 28 - Oct 3', 'Sep 1 - 30, 2026' "
    "or an ISO date 'YYYY-MM-DD'."
)


@dataclass(frozen=True)
class DateRange:
    """Resolved calendar range (inclusive)."""

    start: date
    end: date


def _today() -> date:
    """Current UTC calendar date (patchable in tests)."""
    return datetime.now(UTC).date()


def _month(token: str) -> int:
    month = _MONTHS.get(token.lower())
    if month is None:
        raise ValueError(f"Unrecognized month '{token}' in date_range.")
    return month


def _make_date(year: int, month: int, day: int) -> date:
    try:
        return date(year, month, day)
    except ValueError as exc:
        raise ValueError(f"date_range contains an invalid calendar date ({exc}).") from exc


def _parse_iso(value: str) -> date:
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise ValueError(f"date_range contains an invalid calendar date ({exc}).") from exc


def parse_date_range(date_range: str, *, today: date | None = None) -> DateRange:
    """
    Parse a ``date_range`` label into real start/end dates.

    Raises:
        ValueError: When the label is empty, does not match an accepted grammar,
            contains an impossible date, or ends before it starts.
    """
    normalized = " ".join((date_range or "").split())
    if not normalized:
        raise ValueError("date_range is required.")

    iso_single = _ISO_DATE.match(normalized)
    if iso_single:
        day = _parse_iso(iso_single.group(1))
        return DateRange(start=day, end=day)

    iso_range = _ISO_RANGE.match(normalized)
    if iso_range:
        start = _parse_iso(iso_range.group(1))
        end = _parse_iso(iso_range.group(2))
        if start > end:
            raise ValueError("date_range end date must not be before its start date.")
        return DateRange(start=start, end=end)

    match = _HUMAN_RANGE.match(normalized)
    if match is None:
        raise ValueError(_FORMAT_HINT)

    m1 = _month(match.group("m1"))
    d1 = int(match.group("d1"))
    explicit_end_month = match.group("m2") is not None
    m2 = _month(match.group("m2")) if explicit_end_month else m1
    d2 = int(match.group("d2"))
    y1 = int(match.group("y1")) if match.group("y1") else None
    y2 = int(match.group("y2")) if match.group("y2") else None

    if not explicit_end_month and d2 < d1:
        raise ValueError(
            "date_range end day must not be before the start day "
            "(name the end month for ranges spanning months, e.g. 'Dec 28 - Jan 3').",
        )

    # Whether the end month/day falls before the start month/day within a year,
    # i.e. the range crosses New Year when both ends share an implicit year.
    wraps = (m2, d2) < (m1, d1)

    if y1 is not None and y2 is not None:
        start, end = _make_date(y1, m1, d1), _make_date(y2, m2, d2)
    elif y2 is not None:
        end = _make_date(y2, m2, d2)
        start = _make_date(y2 - 1 if wraps else y2, m1, d1)
    elif y1 is not None:
        start = _make_date(y1, m1, d1)
        end = _make_date(y1 + 1 if wraps else y1, m2, d2)
    else:
        reference = today or _today()
        candidates: list[DateRange] = []
        for offset in _YEAR_WINDOW:
            year = reference.year + offset
            try:
                candidates.append(
                    DateRange(
                        start=date(year, m1, d1),
                        end=date(year + 1 if wraps else year, m2, d2),
                    )
                )
            except ValueError:
                continue
        if not candidates:
            # Re-raise the precise error for the (impossible) day.
            _make_date(reference.year, m1, d1)
            _make_date(reference.year, m2, d2)
            raise ValueError("date_range contains an invalid calendar date.")
        upcoming = [candidate for candidate in candidates if candidate.end >= reference]
        return min(upcoming, key=lambda candidate: candidate.start)

    if start > end:
        raise ValueError("date_range end date must not be before its start date.")
    return DateRange(start=start, end=end)


def validate_date_range_format(date_range: str) -> str:
    """
    Validate a ``date_range`` label and return it trimmed.

    Raises:
        ValueError: When :func:`parse_date_range` rejects the label.
    """
    parse_date_range(date_range)
    return date_range.strip()


def derive_sort_end_date(date_range: str, *, today: date | None = None) -> date:
    """Return the resolved end date of a ``date_range`` label (stored as ``end_date``)."""
    return parse_date_range(date_range, today=today).end
