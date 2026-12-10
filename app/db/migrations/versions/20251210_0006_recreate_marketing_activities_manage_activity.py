"""Recreate marketing_activities for manage-activity schema.

Revision ID: 20251210_0006
Revises: 20251210_0005
Create Date: 2025-12-10
"""

from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "20251210_0006"
down_revision = "20251210_0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_index("ix_marketing_activities_activity_date", table_name="marketing_activities")
    op.drop_table("marketing_activities")

    op.create_table(
        "marketing_activities",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("activity_name", sa.String(length=120), nullable=False),
        sa.Column("activity_type", sa.String(length=50), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("campaign_code", sa.String(length=50), nullable=True),
        sa.Column("notification_email", sa.String(length=320), nullable=True),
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
        "uq_marketing_activities_name_active",
        "marketing_activities",
        [sa.text("lower(activity_name)")],
        unique=True,
        postgresql_where=sa.text("is_active IS TRUE"),
    )


def downgrade() -> None:
    op.drop_index("uq_marketing_activities_name_active", table_name="marketing_activities")
    op.drop_table("marketing_activities")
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
    op.create_index("ix_marketing_activities_activity_date", "marketing_activities", ["activity_date"])