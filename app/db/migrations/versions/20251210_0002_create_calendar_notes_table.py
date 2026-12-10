"""Create calendar_notes table.

Revision ID: 20251210_0002
Revises: 20251210_0001
Create Date: 2025-12-10
"""

from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "20251210_0002"
down_revision = "20251210_0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Create calendar_notes table."""
    op.create_table(
        "calendar_notes",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("title", sa.String(length=120), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("created_by_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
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
        sa.ForeignKeyConstraint(["created_by_id"], ["users.id"]),
    )
    op.create_index("ix_calendar_notes_created_by_id", "calendar_notes", ["created_by_id"])


def downgrade() -> None:
    """Drop calendar_notes table."""
    op.drop_index("ix_calendar_notes_created_by_id", table_name="calendar_notes")
    op.drop_table("calendar_notes")