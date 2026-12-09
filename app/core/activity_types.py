"""Allowed marketing activity type values."""

from typing import Final

ALLOWED_ACTIVITY_TYPES: Final[frozenset[str]] = frozenset(
    {
        "Blog",
        "Event",
        "Email",
        "SMS",
        "Social",
        "Offers and Campaigns",
        "Stories and Sends",
        "Seasonal Priorities",
    }
)

ALLOWED_ACTIVITY_TYPES_LIST: Final[list[str]] = sorted(ALLOWED_ACTIVITY_TYPES)