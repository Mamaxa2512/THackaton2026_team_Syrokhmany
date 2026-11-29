"""add event announcements

Revision ID: 8d2f6b41c9a7
Revises: c7a1e5d24b90
Create Date: 2026-11-29 13:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "8d2f6b41c9a7"
down_revision: str | Sequence[str] | None = "c7a1e5d24b90"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "event_announcements",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("event_id", sa.Uuid(), nullable=False),
        sa.Column("created_by_id", sa.Uuid(), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column(
            "audience",
            sa.Enum(
                "ALL_REGISTERED",
                "SESSION_PLANS",
                name="announcement_audience",
                native_enum=False,
                create_constraint=True,
            ),
            nullable=False,
        ),
        sa.Column("recipient_count", sa.Integer(), nullable=False),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["created_by_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["event_id"], ["events.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_event_announcements_created_by_id"),
        "event_announcements",
        ["created_by_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_event_announcements_event_id"),
        "event_announcements",
        ["event_id"],
        unique=False,
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(
        op.f("ix_event_announcements_event_id"),
        table_name="event_announcements",
    )
    op.drop_index(
        op.f("ix_event_announcements_created_by_id"),
        table_name="event_announcements",
    )
    op.drop_table("event_announcements")
