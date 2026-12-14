"""Unit tests for campaign code generation."""

from datetime import date

from app.utils.campaign_code import generate_campaign_code, generate_unique_campaign_code


def test_format_matches_docstring() -> None:
    """C{month}-M{monday-based week of month}-Y{yy}."""
    # 2026-09-01 is a Tuesday: Sep 1-6 is week 1, Monday Sep 7 starts week 2.
    assert generate_campaign_code(activity_date=date(2026, 9, 1)) == "C9-M1-Y26"
    assert generate_campaign_code(activity_date=date(2026, 9, 6)) == "C9-M1-Y26"
    assert generate_campaign_code(activity_date=date(2026, 9, 7)) == "C9-M2-Y26"
    assert generate_campaign_code(activity_date=date(2026, 9, 30)) == "C9-M5-Y26"


def test_unique_code_retries_on_collision() -> None:
    """Taken codes get a numeric suffix until a free one is found."""
    taken = {"C9-M1-Y26", "C9-M1-Y26-1"}
    code = generate_unique_campaign_code(
        activity_date=date(2026, 9, 1),
        is_taken=lambda candidate: candidate in taken,
    )
    assert code == "C9-M1-Y26-2"
