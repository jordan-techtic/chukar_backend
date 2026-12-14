"""Campaign code generation helpers."""

from collections.abc import Callable
from datetime import date

# activities.campaign_code is String(50).
CAMPAIGN_CODE_MAX_LENGTH = 50
_MAX_SUFFIX_ATTEMPTS = 1000


def generate_campaign_code(*, activity_date: date, activity_type: str | None = None) -> str:
    """
    Generate a campaign code in ``C{month}-M{monday_week}-Y{yy}`` style.

    ``monday_week`` is the 1-based index of the Monday-started week of the month that
    contains ``activity_date`` (days before the month's first Monday are week 1).
    Example: 2023-09-15 -> ``C9-M3-Y23``.

    ``activity_type`` is accepted for backward compatibility and does not affect the code.
    """
    del activity_type
    month = activity_date.month
    monday_index = _monday_week_index(activity_date)
    year_suffix = activity_date.year % 100
    return f"C{month}-M{monday_index}-Y{year_suffix:02d}"


def generate_unique_campaign_code(
    *,
    activity_date: date,
    is_taken: Callable[[str], bool],
) -> str:
    """
    Generate a campaign code, appending ``-1``, ``-2``, ... until ``is_taken`` is False.

    Raises:
        RuntimeError: When no free code is found within the attempt budget.
    """
    base = generate_campaign_code(activity_date=activity_date)
    if not is_taken(base):
        return base
    for suffix in range(1, _MAX_SUFFIX_ATTEMPTS + 1):
        candidate = f"{base}-{suffix}"
        if not is_taken(candidate):
            return candidate
    raise RuntimeError("Unable to generate a unique campaign code.")


def _monday_week_index(activity_date: date) -> int:
    """Return the 1-based Monday-started week index within the month."""
    first_weekday = activity_date.replace(day=1).weekday()  # Monday == 0
    return ((activity_date.day - 1 + first_weekday) // 7) + 1
