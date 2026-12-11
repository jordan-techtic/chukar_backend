"""Restore Alembic revision recorded in database after a removed autogenerate file.

Revision ID: f2bba6918942
Revises: 20251209_0007
Create Date: 2025-12-09

The database `alembic_version` may still reference this revision id from a prior
local autogenerate/stamp. No schema changes are applied here; models already
match via revisions through 20251209_0007.
"""

from collections.abc import Sequence

revision: str = "f2bba6918942"
down_revision: str | None = "20251209_0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """No-op placeholder to align revision graph with the database."""
    pass


def downgrade() -> None:
    """No-op placeholder."""
    pass