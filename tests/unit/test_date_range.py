"""Unit tests for strict date_range parsing (CF-311)."""

from datetime import date

import pytest

from app.utils.date_range import derive_sort_end_date, parse_date_range

TODAY = date(2026, 12, 14)


@pytest.mark.parametrize(
    ("label", "start", "end"),
    [
        ("Sep 1 - 30", date(2027, 9, 1), date(2027, 9, 30)),
        ("sep 1-13", date(2027, 9, 1), date(2027, 9, 13)),
        ("Dec 10 - 20", date(2026, 12, 10), date(2026, 12, 20)),
        ("Dec 14 - 14", date(2026, 12, 14), date(2026, 12, 14)),
        ("Dec 1 - 5", date(2027, 12, 1), date(2027, 12, 5)),
        ("Sep 28 - Oct 3", date(2027, 9, 28), date(2027, 10, 3)),
        ("September 1 - 30", date(2027, 9, 1), date(2027, 9, 30)),
        ("Sep 1 - 30, 2024", date(2024, 9, 1), date(2024, 9, 30)),
        ("Sep 1, 2024 - Oct 2, 2024", date(2024, 9, 1), date(2024, 10, 2)),
        ("2025-03-04", date(2025, 3, 4), date(2025, 3, 4)),
        ("2025-03-04 - 2025-03-09", date(2025, 3, 4), date(2025, 3, 9)),
    ],
)
def test_parse_valid_ranges(label: str, start: date, end: date) -> None:
    """Supported grammars parse to real calendar dates."""
    parsed = parse_date_range(label, today=TODAY)
    assert (parsed.start, parsed.end) == (start, end)


def test_january_entered_in_december_rolls_to_next_year() -> None:
    """Regression: a January range typed in December must not land in the past year."""
    parsed = parse_date_range("Jan 3 - 5", today=TODAY)
    assert parsed.start == date(2027, 1, 3)
    assert derive_sort_end_date("Jan 3 - 5", today=TODAY) == date(2027, 1, 5)


def test_no_year_picks_nearest_upcoming_occurrence() -> None:
    """Without a year, a range that already ended this year moves to next year."""
    assert parse_date_range("Dec 1 - 13", today=TODAY).start == date(2027, 12, 1)
    in_progress = parse_date_range("Dec 13 - 15", today=TODAY)
    assert (in_progress.start, in_progress.end) == (date(2026, 12, 13), date(2026, 12, 15))


def test_cross_year_range_rolls_end_forward() -> None:
    """Dec 28 - Jan 3 spans the new year instead of ending before it starts."""
    parsed = parse_date_range("Dec 28 - Jan 3", today=TODAY)
    assert parsed.start == date(2026, 12, 28)
    assert parsed.end == date(2027, 1, 3)


def test_explicit_end_year_on_cross_year_range() -> None:
    """Year on the end only: start falls in the previous year when needed."""
    parsed = parse_date_range("Dec 28 - Jan 3, 2027", today=TODAY)
    assert parsed.start == date(2026, 12, 28)
    assert parsed.end == date(2027, 1, 3)


def test_leap_day_without_year_picks_a_leap_year() -> None:
    """Feb 29 without a year resolves to the nearest year where it exists."""
    parsed = parse_date_range("Feb 29 - Mar 1", today=TODAY)
    assert parsed.start == date(2028, 2, 29)


@pytest.mark.parametrize(
    "label",
    [
        "Feb 1 - 31",
        "Feb 30 - Mar 2",
        "Xyz 1 - 5",
        "foo - bar",
        "Dec 28 - 3",
        "Sep 0 - 3",
        "Sep 1 - 30, 2024 extra",
        "2025-02-30",
        "2025-03-09 - 2025-03-04",
        "Sep 5, 2025 - Sep 1, 2025",
        "",
        "   ",
        " - ",
    ],
)
def test_parse_rejects_invalid(label: str) -> None:
    """Unknown months, impossible days, garbage, and inverted ranges are rejected."""
    with pytest.raises(ValueError):
        parse_date_range(label, today=TODAY)
