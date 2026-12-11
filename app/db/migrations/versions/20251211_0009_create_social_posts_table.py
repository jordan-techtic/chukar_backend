"""Create social_posts table.

Revision ID: 20251211_0009
Revises: 20251211_0008
Create Date: 2025-12-11

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20251211_0009"
down_revision: str | None = "20251211_0008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create social_posts table."""
    op.create_table(
        "social_posts",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("event_date", sa.DateTime(timezone=True), nullable=False),
        sa.Column("image_url", sa.String(length=2048), nullable=True),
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
    op.create_index("ix_social_posts_title", "social_posts", ["title"], unique=False)
    op.create_index("ix_social_posts_event_date", "social_posts", ["event_date"], unique=False)


def downgrade() -> None:
    """Drop social_posts table."""
    op.drop_index("ix_social_posts_event_date", table_name="social_posts")
    op.drop_index("ix_social_posts_title", table_name="social_posts")
    op.drop_table("social_posts")