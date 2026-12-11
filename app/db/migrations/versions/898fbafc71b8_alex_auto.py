"""alex auto — revision graph placeholder (schema through 20251211_0013).

Revision ID: 898fbafc71b8
Revises: 20251211_0013
Create Date: 2026-12-11 12:09:05.821723

Autogenerate against an out-of-sync database duplicated DDL already covered by
numbered migrations (20251209_0001–20251211_0013). Re-applying that script fails
when legacy `users` rows exist (e.g. NOT NULL `first_name` without backfill).
Keep this revision id for databases targeting head; do not re-run the removed ops.
"""

from collections.abc import Sequence

revision: str = "898fbafc71b8"
down_revision: str | None = "20251211_0013"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """No-op; apply schema via numbered migrations through 20251211_0013."""
    pass


def downgrade() -> None:
    """No-op placeholder."""
    pass