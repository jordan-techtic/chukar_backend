"""Allow-listed sort fields for activity list endpoints."""

from typing import Final

ALLOWED_ACTIVITY_SORT_FIELDS: Final[frozenset[str]] = frozenset(
    {"name", "date_range", "created_at"},
)
DEFAULT_ACTIVITY_SORT_FIELD: Final[str] = "created_at"