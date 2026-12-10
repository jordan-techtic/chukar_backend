"""Add team_role and last_active_at to users.

Revision ID: 20251210_0008
Revises: 20251210_0007
Create Date: 2025-12-10
"""

from __future__ import annotations

import sqlalchemy as sa

from alembic import op

revision = "20251210_0008"
down_revision = "20251210_0007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column("team_role", sa.String(length=20), nullable=False, server_default="User"),
    )
    op.add_column(
        "users",
        sa.Column("last_active_at", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("users", "last_active_at")
    op.drop_column("users", "team_role")