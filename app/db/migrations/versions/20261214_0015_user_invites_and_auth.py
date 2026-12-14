"""User invites, token versioning, last login, case-insensitive unique email.

Revision ID: 20261214_0015
Revises: 20261214_0014
Create Date: 2026-12-14

- users: token_version (int, default 0), last_login_at, invited_at, invite_accepted_at.
- user_invites: single-use invite tokens, stored as SHA-256 hashes.
- Emails are lowercased and a functional unique index on lower(email) is added.
  The upgrade aborts (no changes) if existing rows differ only by email case; resolve
  those duplicates manually first. Lowercasing is not reverted by the downgrade.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "20261214_0015"
down_revision: str | None = "20261214_0014"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Add auth/invite columns, user_invites table and lower(email) uniqueness."""
    bind = op.get_bind()
    duplicates = bind.execute(
        sa.text(
            "SELECT lower(email) AS e, count(*) AS n FROM users "
            "GROUP BY lower(email) HAVING count(*) > 1"
        )
    ).fetchall()
    if duplicates:
        raise RuntimeError(
            f"{len(duplicates)} email(s) exist in multiple letter cases in users; "
            "merge or rename those accounts before running migration 20261214_0015."
        )

    op.add_column(
        "users",
        sa.Column("token_version", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column("users", sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("users", sa.Column("invited_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column(
        "users", sa.Column("invite_accepted_at", sa.DateTime(timezone=True), nullable=True)
    )

    op.execute(sa.text("UPDATE users SET email = lower(email) WHERE email <> lower(email)"))
    op.create_index(
        "uq_users_email_lower",
        "users",
        [sa.text("lower(email)")],
        unique=True,
    )

    op.create_table(
        "user_invites",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("invited_by_id", sa.Uuid(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["invited_by_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("token_hash", name="uq_user_invites_token_hash"),
    )
    op.create_index("ix_user_invites_user_id", "user_invites", ["user_id"])


def downgrade() -> None:
    """Drop invite table, new columns and the lower(email) index (emails stay lowercase)."""
    op.drop_index("ix_user_invites_user_id", table_name="user_invites")
    op.drop_table("user_invites")
    op.drop_index("uq_users_email_lower", table_name="users")
    with op.batch_alter_table("users") as batch:
        batch.drop_column("invite_accepted_at")
        batch.drop_column("invited_at")
        batch.drop_column("last_login_at")
        batch.drop_column("token_version")
