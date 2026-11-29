"""add role label and on-site check-in to event staff

Revision ID: c7a1e5d24b90
Revises: d1a4c7e9f2b3
Create Date: 2026-11-29 12:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "c7a1e5d24b90"
down_revision: str | Sequence[str] | None = "d1a4c7e9f2b3"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        "event_staff",
        sa.Column("role_label", sa.String(length=120), nullable=True),
    )
    op.add_column(
        "event_staff",
        sa.Column("checked_in_at", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column("event_staff", "checked_in_at")
    op.drop_column("event_staff", "role_label")
