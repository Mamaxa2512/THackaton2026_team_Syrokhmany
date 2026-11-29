"""Add speech text to sessions.

Revision ID: d8e6c1a4f209
Revises: a214c5e87d30
Create Date: 2026-11-29 05:15:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "d8e6c1a4f209"
down_revision: str | Sequence[str] | None = "a214c5e87d30"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("sessions", sa.Column("speech_text", sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column("sessions", "speech_text")
