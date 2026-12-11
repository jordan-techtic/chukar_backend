"""Campaign code generation helpers."""

from datetime import date


def generate_campaign_code(*, activity_date: date, activity_type: str) -> str:
    """Generate a campaign code in C{month}-M{monday}-Y{yy} style."""
    month = activity_date.month
    monday_index = _monday_week_index(activity_date)
    year_suffix = activity_date.year % 100
    type_initial = activity_type.strip()[:1].upper() if activity_type.strip() else "A"
    return f"C{month}-{type_initial}{monday_index}-Y{year_suffix:02d}"


def _monday_week_index(activity_date: date) -> int:
    """Return 1-based week index within the month (Monday-based weeks)."""
    return ((activity_date.day - 1) // 7) + 1