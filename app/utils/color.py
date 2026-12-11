"""Hex color validation helpers."""

import re

_HEX_PATTERN = re.compile(r"^#(?:[0-9A-Fa-f]{3}|[0-9A-Fa-f]{6})$")


def is_valid_hex_color(value: str) -> bool:
    """Return True when value is a #RGB or #RRGGBB hex color."""
    return bool(_HEX_PATTERN.match(value.strip()))


def normalize_hex_color(value: str) -> str:
    """Normalize a valid hex color to #RRGGBB uppercase."""
    stripped = value.strip()
    if not is_valid_hex_color(stripped):
        raise ValueError("Invalid hex color format.")
    if len(stripped) == 4:
        r, g, b = stripped[1], stripped[2], stripped[3]
        return f"#{r}{r}{g}{g}{b}{b}".upper()
    return stripped.upper()