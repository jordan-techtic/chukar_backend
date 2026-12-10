"""Create marketing_events and marketing_activities tables.

Revision ID: 20251210_0004
Revises: 20251210_0003
Create Date: 2025-12-10
"""

from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "20251210_0004"
down_revision = "20251210_0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Create annual calendar tables."""
    op.create_table(
        "marketing_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("start_date", sa.DateTime(timezone=True), nullable=False),
        sa.Column("end_date", sa.DateTime(timezone=True), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("campaign_code", sa.String(length=50), nullable=True),
        sa.Column("cost", sa.Numeric(12, 2), nullable=True),
        sa.Column("email", sa.String(length=320), nullable=True),
        sa.Column("address", sa.String(length=500), nullable=True),
        sa.Column("link", sa.String(length=2048), nullable=True),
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
    )
    op.create_index("ix_marketing_events_start_date", "marketing_events", ["start_date"])

    op.create_table(
        "marketing_activities",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("activity_date", sa.DateTime(timezone=True), nullable=False),
        sa.Column("campaign_code", sa.String(length=50), nullable=True),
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
        sa.UniqueConstraint("campaign_code", name="uq_marketing_activities_campaign_code"),
    )
    op.create_index(
        "ix_marketing_activities_activity_date",
        "marketing_activities",
        ["activity_date"],
    )


def downgrade() -> None:
    """Drop annual calendar tables."""
    op.drop_index("ix_marketing_activities_activity_date", table_name="marketing_activities")
    op.drop_table("marketing_activities")
    op.drop_index("ix_marketing_events_start_date", table_name="marketing_events")
    op.drop_table("marketing_events")