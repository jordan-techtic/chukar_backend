"""Placeholder revision recorded in alembic_version (prior autogenerate).

Revision ID: 3a8da323c242
Revises: 20251210_0008
Create Date: 2026-12-09

The database may still reference this revision id from a removed autogenerate
file. Schema is owned by revisions through 20251210_0008; this node is a no-op
so Alembic can resolve the revision graph for autogenerate and upgrades.
"""

from __future__ import annotations

revision = "3a8da323c242"
down_revision = "20251210_0008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """No-op placeholder."""


def downgrade() -> None:
    """No-op placeholder."""