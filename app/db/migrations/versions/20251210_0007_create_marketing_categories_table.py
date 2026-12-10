"""Create marketing_categories table.

Revision ID: 20251210_0007
Revises: 20251210_0006
Create Date: 2025-12-10
"""

from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "20251210_0007"
down_revision = "20251210_0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "marketing_categories",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("category_name", sa.String(length=100), nullable=False),
        sa.Column("description", sa.String(length=255), nullable=True),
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
    op.create_index(
        "uq_marketing_categories_name_active",
        "marketing_categories",
        [sa.text("lower(category_name)")],
        unique=True,
        postgresql_where=sa.text("is_active IS TRUE"),
    )


def downgrade() -> None:
    op.drop_index("uq_marketing_categories_name_active", table_name="marketing_categories")
    op.drop_table("marketing_categories")