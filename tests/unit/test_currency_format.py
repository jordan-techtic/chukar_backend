"""Unit tests for USD currency formatting."""

from app.utils.currency_format import format_usd_currency


def test_format_usd_currency() -> None:
    """Formats decimal strings as USD."""
    assert format_usd_currency("2882.97") == "$2,882.97"
    assert format_usd_currency("0.00") == "$0.00"