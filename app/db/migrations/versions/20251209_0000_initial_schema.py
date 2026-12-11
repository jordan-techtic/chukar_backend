"""Initial empty revision for PostgreSQL connectivity.

Revision ID: 20251209_0000
Revises:
Create Date: 2025-12-09

"""

from collections.abc import Sequence

revision: str = "20251209_0000"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Apply revision."""
    pass


def downgrade() -> None:
    """Revert revision."""
    pass