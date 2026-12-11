"""Add management_role for manage-users screen.

Revision ID: 20251211_0011
Revises: 20251211_0010
Create Date: 2025-12-11

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20251211_0011"
down_revision: str | None = "20251211_0010"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Add management_role column for invited users."""
    op.add_column(
        "users",
        sa.Column("management_role", sa.String(length=32), nullable=False, server_default="User"),
    )


def downgrade() -> None:
    """Remove management_role column."""
    op.drop_column("users", "management_role")