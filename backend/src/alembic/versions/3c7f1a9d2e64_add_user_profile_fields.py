"""Add profile fields to users.

Revision ID: 3c7f1a9d2e64
Revises: 8d4a2f6b1c90
Create Date: 2026-11-29 01:50:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "3c7f1a9d2e64"
down_revision: str | Sequence[str] | None = "8d4a2f6b1c90"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("users", sa.Column("nickname", sa.String(length=80), nullable=True))
    op.add_column("users", sa.Column("company", sa.String(length=160), nullable=True))
    op.add_column("users", sa.Column("contacts", sa.Text(), nullable=True))
    op.add_column("users", sa.Column("avatar_url", sa.Text(), nullable=True))
    op.create_check_constraint(
        "ck_users_contacts_length",
        "users",
        "contacts IS NULL OR length(contacts) <= 1000",
    )
    op.create_check_constraint(
        "ck_users_avatar_url_length",
        "users",
        "avatar_url IS NULL OR length(avatar_url) <= 350000",
    )


def downgrade() -> None:
    op.drop_constraint("ck_users_avatar_url_length", "users", type_="check")
    op.drop_constraint("ck_users_contacts_length", "users", type_="check")
    op.drop_column("users", "avatar_url")
    op.drop_column("users", "contacts")
    op.drop_column("users", "company")
    op.drop_column("users", "nickname")
