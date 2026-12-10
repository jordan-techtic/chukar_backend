"""Allowed marketing activity type labels for manage-activity APIs."""

from __future__ import annotations

from typing import Literal

MarketingActivityTypeLiteral = Literal[
    "Blog post",
    "Email send",
    "SMS send",
    "Social post",
]

ALLOWED_MARKETING_ACTIVITY_TYPES: frozenset[str] = frozenset(
    {
        "Blog post",
        "Email send",
        "SMS send",
        "Social post",
    }
)