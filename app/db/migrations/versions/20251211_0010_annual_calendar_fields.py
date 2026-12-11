"""Add annual calendar fields to events and activities.

Revision ID: 20251211_0010
Revises: 20251211_0009
Create Date: 2025-12-11

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20251211_0010"
down_revision: str | None = "20251211_0009"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Add campaign_code, cost, and scheduled_date columns."""
    op.add_column(
        "calendar_events",
        sa.Column("campaign_code", sa.String(length=50), nullable=True),
    )
    op.add_column(
        "calendar_events",
        sa.Column("cost", sa.Numeric(precision=12, scale=2), nullable=True),
    )
    op.create_index(
        "ix_calendar_events_campaign_code",
        "calendar_events",
        ["campaign_code"],
        unique=False,
    )

    op.add_column(
        "activities",
        sa.Column("campaign_code", sa.String(length=50), nullable=True),
    )
    op.add_column(
        "activities",
        sa.Column("scheduled_date", sa.Date(), nullable=True),
    )
    op.create_index(
        "ix_activities_campaign_code",
        "activities",
        ["campaign_code"],
        unique=True,
    )


def downgrade() -> None:
    """Remove annual calendar columns."""
    op.drop_index("ix_activities_campaign_code", table_name="activities")
    op.drop_column("activities", "scheduled_date")
    op.drop_column("activities", "campaign_code")

    op.drop_index("ix_calendar_events_campaign_code", table_name="calendar_events")
    op.drop_column("calendar_events", "cost")
    op.drop_column("calendar_events", "campaign_code")