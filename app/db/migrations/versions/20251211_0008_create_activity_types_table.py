"""Create activity_types table.

Revision ID: 20251211_0008
Revises: bb0dc7e0df75
Create Date: 2025-12-11

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20251211_0008"
down_revision: str | None = "bb0dc7e0df75"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create activity_types table."""
    op.create_table(
        "activity_types",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("activity_name", sa.String(length=255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("email_subject_or_audience_notes", sa.String(length=255), nullable=True),
        sa.Column("color", sa.String(length=7), nullable=False),
        sa.Column("category", sa.String(length=100), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
    )
    op.create_index(
        "ix_activity_types_activity_name",
        "activity_types",
        ["activity_name"],
        unique=True,
    )


def downgrade() -> None:
    """Drop activity_types table."""
    op.drop_index("ix_activity_types_activity_name", table_name="activity_types")
    op.drop_table("activity_types")