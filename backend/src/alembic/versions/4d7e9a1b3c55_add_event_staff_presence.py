"""Add event staff assignment labels and presence.

Revision ID: 4d7e9a1b3c55
Revises: b3c8d1f42a97
Create Date: 2026-12-01 00:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "4d7e9a1b3c55"
down_revision: str | Sequence[str] | None = "b3c8d1f42a97"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("event_staff", sa.Column("role_label", sa.String(length=100), nullable=True))
    op.add_column(
        "event_staff",
        sa.Column("checked_in_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "event_staff",
        sa.Column(
            "from_organizer_membership",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
    )


def downgrade() -> None:
    op.drop_column("event_staff", "from_organizer_membership")
    op.drop_column("event_staff", "checked_in_at")
    op.drop_column("event_staff", "role_label")
