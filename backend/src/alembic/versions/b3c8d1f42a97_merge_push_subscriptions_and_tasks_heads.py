"""merge push subscriptions and tasks heads

Revision ID: b3c8d1f42a97
Revises: 9f2a1c4d8e51, cb7f4e76aae5
Create Date: 2026-11-28 20:50:00.000000

"""

from collections.abc import Sequence

# revision identifiers, used by Alembic.
revision: str = "b3c8d1f42a97"
down_revision: str | Sequence[str] | None = ("9f2a1c4d8e51", "cb7f4e76aae5")
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    pass


def downgrade() -> None:
    """Downgrade schema."""
    pass
