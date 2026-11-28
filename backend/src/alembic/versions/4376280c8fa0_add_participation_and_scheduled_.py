"""add participation and scheduled notifications

Revision ID: 4376280c8fa0
Revises: 5b5c8beb79ec
Create Date: 2026-11-28 18:54:25.028311

"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "4376280c8fa0"
down_revision: str | Sequence[str] | None = "5b5c8beb79ec"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

registration_status = postgresql.ENUM(
    "PENDING",
    "CONFIRMED",
    "CANCELLED",
    "ATTENDED",
    "NO_SHOW",
    name="registration_status",
    create_type=False,
)
notification_type = postgresql.ENUM(
    "SLOT_REMINDER",
    "PLAN_DIGEST",
    "SCHEDULE_CHANGE",
    "REGISTRATION_CONFIRMED",
    "EVENT_REMINDER",
    "TASK_ASSIGNED",
    "TASK_DUE",
    "EVENT_CANCELLED",
    name="notification_type",
    create_type=False,
)
notification_status = postgresql.ENUM(
    "SCHEDULED",
    "SENT",
    "FAILED",
    "CANCELLED",
    name="notification_status",
    create_type=False,
)
delivery_channel = postgresql.ENUM(
    "PUSH",
    "EMAIL",
    name="delivery_channel",
    create_type=False,
)


def upgrade() -> None:
    """Upgrade schema."""
    bind = op.get_bind()
    registration_status.create(bind, checkfirst=True)
    notification_type.create(bind, checkfirst=True)
    notification_status.create(bind, checkfirst=True)
    delivery_channel.create(bind, checkfirst=True)

    op.create_table(
        "event_registrations",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("event_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column(
            "status",
            registration_status,
            server_default="CONFIRMED",
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("checked_in_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["event_id"], ["events.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("event_id", "user_id", name="uq_event_registrations_event_user"),
    )
    op.create_index(
        op.f("ix_event_registrations_event_id"), "event_registrations", ["event_id"], unique=False
    )
    op.create_index(
        op.f("ix_event_registrations_user_id"), "event_registrations", ["user_id"], unique=False
    )
    op.create_table(
        "agenda_selections",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("agenda_item_id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["agenda_item_id"], ["agenda_items.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "agenda_item_id", name="uq_agenda_selections_user_item"),
    )
    op.create_index(
        op.f("ix_agenda_selections_agenda_item_id"),
        "agenda_selections",
        ["agenda_item_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_agenda_selections_user_id"), "agenda_selections", ["user_id"], unique=False
    )
    op.create_table(
        "scheduled_notifications",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("event_id", sa.Uuid(), nullable=True),
        sa.Column("agenda_item_id", sa.Uuid(), nullable=True),
        sa.Column(
            "type",
            notification_type,
            nullable=False,
        ),
        sa.Column("dedupe_key", sa.String(length=255), nullable=False),
        sa.Column(
            "params",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column("send_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "status",
            notification_status,
            server_default="SCHEDULED",
            nullable=False,
        ),
        sa.Column(
            "channel",
            delivery_channel,
            server_default="EMAIL",
            nullable=False,
        ),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["agenda_item_id"], ["agenda_items.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["event_id"], ["events.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("dedupe_key", name="uq_scheduled_notifications_dedupe_key"),
    )
    op.create_index(
        op.f("ix_scheduled_notifications_agenda_item_id"),
        "scheduled_notifications",
        ["agenda_item_id"],
        unique=False,
    )
    op.create_index(
        "ix_scheduled_notifications_due",
        "scheduled_notifications",
        ["status", "send_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_scheduled_notifications_event_id"),
        "scheduled_notifications",
        ["event_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_scheduled_notifications_send_at"),
        "scheduled_notifications",
        ["send_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_scheduled_notifications_user_id"),
        "scheduled_notifications",
        ["user_id"],
        unique=False,
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(op.f("ix_scheduled_notifications_user_id"), table_name="scheduled_notifications")
    op.drop_index(op.f("ix_scheduled_notifications_send_at"), table_name="scheduled_notifications")
    op.drop_index(op.f("ix_scheduled_notifications_event_id"), table_name="scheduled_notifications")
    op.drop_index("ix_scheduled_notifications_due", table_name="scheduled_notifications")
    op.drop_index(
        op.f("ix_scheduled_notifications_agenda_item_id"), table_name="scheduled_notifications"
    )
    op.drop_table("scheduled_notifications")
    op.drop_index(op.f("ix_agenda_selections_user_id"), table_name="agenda_selections")
    op.drop_index(op.f("ix_agenda_selections_agenda_item_id"), table_name="agenda_selections")
    op.drop_table("agenda_selections")
    op.drop_index(op.f("ix_event_registrations_user_id"), table_name="event_registrations")
    op.drop_index(op.f("ix_event_registrations_event_id"), table_name="event_registrations")
    op.drop_table("event_registrations")

    bind = op.get_bind()
    delivery_channel.drop(bind, checkfirst=True)
    notification_status.drop(bind, checkfirst=True)
    notification_type.drop(bind, checkfirst=True)
    registration_status.drop(bind, checkfirst=True)
