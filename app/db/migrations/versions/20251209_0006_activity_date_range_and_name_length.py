"""Add date_range and widen activity_name on activities.

Revision ID: 20251209_0006
Revises: 20251209_0005
Create Date: 2025-12-09

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20251209_0006"
down_revision: str | None = "20251209_0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Add date_range column and widen activity_name."""
    with op.batch_alter_table("activities") as batch_op:
        batch_op.alter_column(
            "activity_name",
            existing_type=sa.String(length=100),
            type_=sa.String(length=120),
            existing_nullable=False,
        )
        batch_op.add_column(
            sa.Column(
                "date_range",
                sa.String(length=120),
                nullable=False,
                server_default="",
            ),
        )


def downgrade() -> None:
    """Remove date_range and restore activity_name length."""
    with op.batch_alter_table("activities") as batch_op:
        batch_op.drop_column("date_range")
        batch_op.alter_column(
            "activity_name",
            existing_type=sa.String(length=120),
            type_=sa.String(length=100),
            existing_nullable=False,
        )