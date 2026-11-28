"""merge event ownership and participation

Revision ID: 375b106ec627
Revises: 132c267c115f, 4376280c8fa0
Create Date: 2026-11-28 19:14:16.274778

"""

from collections.abc import Sequence

# revision identifiers, used by Alembic.
revision: str = "375b106ec627"
down_revision: str | Sequence[str] | None = ("132c267c115f", "4376280c8fa0")
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    pass


def downgrade() -> None:
    """Downgrade schema."""
    pass
