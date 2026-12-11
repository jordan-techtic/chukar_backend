"""Create activities table.

Revision ID: 20251209_0004
Revises: 20251209_0003
Create Date: 2025-12-09

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20251209_0004"
down_revision: str | None = "20251209_0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create activities table."""
    op.create_table(
        "activities",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("activity_name", sa.String(length=100), nullable=False),
        sa.Column("event_title", sa.String(length=100), nullable=False),
        sa.Column("event_subtitle", sa.String(length=100), nullable=False, server_default=""),
        sa.Column("activity_type", sa.String(length=64), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=False),
        sa.Column("created_by_id", sa.Uuid(as_uuid=True), nullable=True),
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
        sa.ForeignKeyConstraint(["created_by_id"], ["users.id"], ondelete="SET NULL"),
    )
    op.create_index("ix_activities_activity_name", "activities", ["activity_name"], unique=False)
    op.create_index("ix_activities_event_title", "activities", ["event_title"], unique=False)
    op.create_index("ix_activities_end_date", "activities", ["end_date"], unique=False)
    op.create_index(
        "uq_activities_event_title_end_date",
        "activities",
        ["event_title", "end_date"],
        unique=True,
    )
    op.create_index(
        "uq_activities_name_end_date",
        "activities",
        ["activity_name", "end_date"],
        unique=True,
    )


def downgrade() -> None:
    """Drop activities table."""
    op.drop_index("uq_activities_name_end_date", table_name="activities")
    op.drop_index("uq_activities_event_title_end_date", table_name="activities")
    op.drop_index("ix_activities_end_date", table_name="activities")
    op.drop_index("ix_activities_event_title", table_name="activities")
    op.drop_index("ix_activities_activity_name", table_name="activities")
    op.drop_table("activities")