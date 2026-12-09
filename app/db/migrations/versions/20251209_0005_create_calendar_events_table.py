"""Create calendar_events table.

Revision ID: 20251209_0005
Revises: 20251209_0004
Create Date: 2025-12-09

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20251209_0005"
down_revision: str | None = "20251209_0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create calendar_events table."""
    op.create_table(
        "calendar_events",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("start_date", sa.DateTime(timezone=True), nullable=False),
        sa.Column("end_date", sa.DateTime(timezone=True), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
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
    op.create_index("ix_calendar_events_title", "calendar_events", ["title"], unique=False)
    op.create_index(
        "ix_calendar_events_start_date",
        "calendar_events",
        ["start_date"],
        unique=False,
    )
    op.create_index("ix_calendar_events_end_date", "calendar_events", ["end_date"], unique=False)


def downgrade() -> None:
    """Drop calendar_events table."""
    op.drop_index("ix_calendar_events_end_date", table_name="calendar_events")
    op.drop_index("ix_calendar_events_start_date", table_name="calendar_events")
    op.drop_index("ix_calendar_events_title", table_name="calendar_events")
    op.drop_table("calendar_events")