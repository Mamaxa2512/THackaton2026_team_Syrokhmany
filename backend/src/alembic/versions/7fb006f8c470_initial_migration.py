"""initial migration

Revision ID: 7fb006f8c470
Revises:
Create Date: 2026-11-28 16:08:14.819326

"""

from collections.abc import Sequence

# revision identifiers, used by Alembic.
revision: str = "7fb006f8c470"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    pass


def downgrade() -> None:
    """Downgrade schema."""
    pass
