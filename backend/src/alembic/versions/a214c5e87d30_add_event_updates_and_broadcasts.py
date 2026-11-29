"""Add event updates, preferences and broadcast delivery queue.

Revision ID: a214c5e87d30
Revises: 3c7f1a9d2e64
Create Date: 2026-11-29 12:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "a214c5e87d30"
down_revision: str | Sequence[str] | None = "3c7f1a9d2e64"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "event_updates",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("event_id", sa.Uuid(), nullable=False),
        sa.Column("sender_id", sa.Uuid(), nullable=True),
        sa.Column("audience", sa.String(length=24), nullable=False),
        sa.Column(
            "channel",
            sa.String(length=16),
            server_default="ANNOUNCEMENT",
            nullable=False,
        ),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "length(body) BETWEEN 1 AND 2000",
            name="ck_event_updates_body_length",
        ),
        sa.CheckConstraint(
            "audience IN ('ALL_REGISTERED', 'SESSION_PLANS')",
            name="ck_event_updates_audience",
        ),
        sa.CheckConstraint("channel = 'ANNOUNCEMENT'", name="ck_event_updates_channel"),
        sa.ForeignKeyConstraint(["event_id"], ["events.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["sender_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_event_updates_event_id", "event_updates", ["event_id"])
    op.create_index(
        "ix_event_updates_event_created",
        "event_updates",
        ["event_id", "created_at"],
    )

    op.create_table(
        "event_update_preferences",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("event_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("schedule_changes", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("reminders", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("announcements", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("partners_offers", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["event_id"], ["events.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "event_id",
            "user_id",
            name="uq_event_update_preferences_event_user",
        ),
    )
    op.create_index(
        "ix_event_update_preferences_event_id",
        "event_update_preferences",
        ["event_id"],
    )
    op.create_index(
        "ix_event_update_preferences_user_id",
        "event_update_preferences",
        ["user_id"],
    )

    op.create_table(
        "event_broadcast_deliveries",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("event_update_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column(
            "channel",
            postgresql.ENUM(name="delivery_channel", create_type=False),
            nullable=False,
        ),
        sa.Column("status", sa.String(length=16), server_default="QUEUED", nullable=False),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "channel IN ('EMAIL', 'PUSH')",
            name="ck_event_broadcast_deliveries_channel",
        ),
        sa.CheckConstraint(
            "status IN ('QUEUED', 'SENT', 'FAILED', 'CANCELLED')",
            name="ck_event_broadcast_deliveries_status",
        ),
        sa.ForeignKeyConstraint(["event_update_id"], ["event_updates.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "event_update_id",
            "user_id",
            "channel",
            name="uq_event_broadcast_deliveries_update_user_channel",
        ),
    )
    op.create_index(
        "ix_event_broadcast_deliveries_user_id",
        "event_broadcast_deliveries",
        ["user_id"],
    )
    op.create_index(
        "ix_event_broadcast_deliveries_due",
        "event_broadcast_deliveries",
        ["status", "created_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_event_broadcast_deliveries_due", table_name="event_broadcast_deliveries")
    op.drop_index(
        "ix_event_broadcast_deliveries_user_id",
        table_name="event_broadcast_deliveries",
    )
    op.drop_table("event_broadcast_deliveries")
    op.drop_index(
        "ix_event_update_preferences_user_id",
        table_name="event_update_preferences",
    )
    op.drop_index(
        "ix_event_update_preferences_event_id",
        table_name="event_update_preferences",
    )
    op.drop_table("event_update_preferences")
    op.drop_index("ix_event_updates_event_created", table_name="event_updates")
    op.drop_index("ix_event_updates_event_id", table_name="event_updates")
    op.drop_table("event_updates")
