"""Create marketing_calendar_filters table.

Revision ID: 20251211_0012
Revises: 20251211_0011
Create Date: 2025-12-11

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20251211_0012"
down_revision: str | None = "20251211_0011"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create marketing_calendar_filters table."""
    op.create_table(
        "marketing_calendar_filters",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("fingerprint", sa.String(length=64), nullable=False),
        sa.Column("category_ids", sa.Text(), nullable=False),
        sa.Column("type_ids", sa.Text(), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "user_id",
            "fingerprint",
            name="uq_marketing_calendar_filters_user_fingerprint",
        ),
    )
    op.create_index(
        "ix_marketing_calendar_filters_user_id",
        "marketing_calendar_filters",
        ["user_id"],
    )


def downgrade() -> None:
    """Drop marketing_calendar_filters table."""
    op.drop_index("ix_marketing_calendar_filters_user_id", table_name="marketing_calendar_filters")
    op.drop_table("marketing_calendar_filters")