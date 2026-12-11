"""alex auto — revision graph placeholder (schema already applied in 20251209_0001–0007).

Revision ID: 3a8da323c242
Revises: f2bba6918942
Create Date: 2026-12-09 17:59:33.603141

Earlier autogenerate against an out-of-sync database duplicated changes from
numbered migrations. Keep this revision id for databases stamped at 3a8da323c242;
do not re-apply those DDL operations on a database upgraded through 20251209_0007.
"""

from collections.abc import Sequence

revision: str = "3a8da323c242"
down_revision: str | None = "f2bba6918942"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """No-op; schema matches numbered migrations through 20251209_0007."""
    pass


def downgrade() -> None:
    """No-op placeholder."""
    pass