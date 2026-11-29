"""Add a private email identity to speaker profiles.

Revision ID: a9307c6f14b2
Revises: d8e6c1a4f209
Create Date: 2026-12-01 00:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "a9307c6f14b2"
down_revision: str | Sequence[str] | None = "d8e6c1a4f209"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("speakers", sa.Column("email", sa.String(length=320), nullable=True))
    op.create_unique_constraint("uq_speakers_email", "speakers", ["email"])


def downgrade() -> None:
    op.drop_constraint("uq_speakers_email", "speakers", type_="unique")
    op.drop_column("speakers", "email")
