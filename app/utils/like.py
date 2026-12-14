"""Helpers for safe SQL LIKE / ILIKE search terms."""

LIKE_ESCAPE_CHAR = "\\"
MAX_SEARCH_LENGTH = 100


def like_contains_pattern(term: str) -> str:
    """
    Build a ``%term%`` pattern with LIKE wildcards in ``term`` escaped.

    Use with ``column.ilike(pattern, escape=LIKE_ESCAPE_CHAR)`` so user input such as
    ``50%`` or ``a_b`` is matched literally.
    """
    cleaned = term.strip()[:MAX_SEARCH_LENGTH]
    escaped = (
        cleaned.replace(LIKE_ESCAPE_CHAR, LIKE_ESCAPE_CHAR * 2)
        .replace("%", LIKE_ESCAPE_CHAR + "%")
        .replace("_", LIKE_ESCAPE_CHAR + "_")
    )
    return f"%{escaped}%"
