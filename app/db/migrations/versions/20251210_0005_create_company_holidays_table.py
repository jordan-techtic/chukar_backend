"""Create company_holidays table.

Revision ID: 20251210_0005
Revises: 20251210_0004
Create Date: 2025-12-10
"""

from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "20251210_0005"
down_revision = "20251210_0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "company_holidays",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("holiday_name", sa.String(length=100), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column(
            "company",
            sa.String(length=255),
            nullable=False,
            server_default=sa.text("'Chukar Cherries'"),
        ),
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
    op.create_index("ix_company_holidays_start_date", "company_holidays", ["start_date"])
    op.create_index(
        "uq_company_holidays_name_active",
        "company_holidays",
        [sa.text("lower(holiday_name)")],
        unique=True,
        postgresql_where=sa.text("is_active IS TRUE"),
    )


def downgrade() -> None:
    op.drop_index("uq_company_holidays_name_active", table_name="company_holidays")
    op.drop_index("ix_company_holidays_start_date", table_name="company_holidays")
    op.drop_table("company_holidays")