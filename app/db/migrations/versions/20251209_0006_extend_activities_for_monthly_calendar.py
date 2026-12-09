"""extend activities for monthly calendar CRUD

Revision ID: 20251209_0006
Revises: 20251209_0005
Create Date: 2025-12-09
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "20251209_0006"
down_revision: Union[str, None] = "20251209_0005"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add monthly calendar columns and relax popup-only NOT NULL constraints."""
    op.add_column("activities", sa.Column("name", sa.String(length=120), nullable=True))
    op.add_column("activities", sa.Column("date_range", sa.String(length=120), nullable=True))
    op.add_column(
        "activities",
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
    )
    op.execute(
        sa.text(
            "UPDATE activities SET name = activity_name, "
            "date_range = CAST(end_date AS varchar) WHERE name IS NULL"
        )
    )
    op.alter_column("activities", "name", nullable=False)
    op.alter_column("activities", "date_range", nullable=False)
    op.alter_column("activities", "description", existing_type=sa.Text(), nullable=True)
    op.alter_column("activities", "activity_name", existing_type=sa.String(length=100), nullable=True)
    op.alter_column("activities", "event_title", existing_type=sa.String(length=100), nullable=True)
    op.alter_column("activities", "event_subtitle", existing_type=sa.String(length=100), nullable=True)
    op.alter_column("activities", "activity_type", existing_type=sa.String(length=64), nullable=True)
    op.alter_column("activities", "end_date", existing_type=sa.Date(), nullable=True)
    op.create_index(
        "uq_activities_name_active",
        "activities",
        ["name"],
        unique=True,
        postgresql_where=sa.text("is_active IS TRUE"),
        sqlite_where=sa.text("is_active = 1"),
    )


def downgrade() -> None:
    """Revert monthly calendar columns."""
    op.drop_index("uq_activities_name_active", table_name="activities")
    op.alter_column("activities", "end_date", existing_type=sa.Date(), nullable=False)
    op.alter_column("activities", "activity_type", existing_type=sa.String(length=64), nullable=False)
    op.alter_column("activities", "event_subtitle", existing_type=sa.String(length=100), nullable=False)
    op.alter_column("activities", "event_title", existing_type=sa.String(length=100), nullable=False)
    op.alter_column("activities", "activity_name", existing_type=sa.String(length=100), nullable=False)
    op.alter_column("activities", "description", existing_type=sa.Text(), nullable=False)
    op.drop_column("activities", "is_active")
    op.drop_column("activities", "date_range")
    op.drop_column("activities", "name")