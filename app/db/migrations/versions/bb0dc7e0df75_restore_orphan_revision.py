"""Restore Alembic revision recorded in database after a removed autogenerate file.

Revision ID: bb0dc7e0df75
Revises: 3a8da323c242
Create Date: 2025-12-11

The database `alembic_version` may still reference this revision id from a prior
local autogenerate/stamp. No schema changes are applied here.
"""

from collections.abc import Sequence

revision: str = "bb0dc7e0df75"
down_revision: str | None = "3a8da323c242"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """No-op placeholder to align revision graph with the database."""
    pass


def downgrade() -> None:
    """No-op placeholder."""
    pass