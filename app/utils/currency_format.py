"""Currency formatting helpers."""

from decimal import Decimal, InvalidOperation


def format_usd_currency(amount: str | Decimal) -> str:
    """Format a numeric amount as USD with thousands separators (e.g. $2,882.97)."""
    try:
        normalized = str(amount).replace(",", "").strip()
        value = Decimal(normalized)
    except (InvalidOperation, ValueError):
        value = Decimal("0")
    return f"${value:,.2f}"