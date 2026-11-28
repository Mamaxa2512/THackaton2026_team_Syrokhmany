"""merge event staff and calendar heads

Revision ID: 6db67898d84d
Revises: 150d33c7bc7c, 7a1c9d2e4f6b
Create Date: 2026-11-28 20:14:15.625477

"""

from collections.abc import Sequence

# revision identifiers, used by Alembic.
revision: str = "6db67898d84d"
down_revision: str | Sequence[str] | None = ("150d33c7bc7c", "7a1c9d2e4f6b")
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    pass


def downgrade() -> None:
    """Downgrade schema."""
    pass
