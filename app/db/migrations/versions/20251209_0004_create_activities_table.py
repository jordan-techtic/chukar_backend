"""create activities table

Revision ID: 20251209_0004
Revises: 20251209_0003
Create Date: 2025-12-09
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "20251209_0004"
down_revision: Union[str, None] = "20251209_0003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create activities table with uniqueness on event_title and name+end_date."""
    op.create_table(
        "activities",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("activity_name", sa.String(length=100), nullable=False),
        sa.Column("event_title", sa.String(length=100), nullable=False),
        sa.Column("event_subtitle", sa.String(length=100), nullable=False),
        sa.Column("activity_type", sa.String(length=64), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("event_title", name="uq_activities_event_title"),
        sa.UniqueConstraint("activity_name", "end_date", name="uq_activities_name_end_date"),
    )


def downgrade() -> None:
    """Drop activities table."""
    op.drop_table("activities")