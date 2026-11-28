"""add calendar connections, event links and sync jobs

Revision ID: 7a1c9d2e4f6b
Revises: 375b106ec627
Create Date: 2026-11-28 20:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "7a1c9d2e4f6b"
down_revision: str | Sequence[str] | None = "375b106ec627"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

calendar_provider = postgresql.ENUM(
    "GOOGLE",
    "MICROSOFT",
    name="calendar_provider",
    create_type=False,
)
calendar_connection_status = postgresql.ENUM(
    "ACTIVE",
    "REAUTH_REQUIRED",
    "REVOKED",
    "ERROR",
    name="calendar_connection_status",
    create_type=False,
)
calendar_link_state = postgresql.ENUM(
    "SYNCED",
    "MISSING_EXTERNALLY",
    "ERROR",
    name="calendar_link_state",
    create_type=False,
)
calendar_sync_job_status = postgresql.ENUM(
    "PENDING",
    "RUNNING",
    "DONE",
    "FAILED",
    name="calendar_sync_job_status",
    create_type=False,
)


def upgrade() -> None:
    """Upgrade schema."""
    bind = op.get_bind()
    calendar_provider.create(bind, checkfirst=True)
    calendar_connection_status.create(bind, checkfirst=True)
    calendar_link_state.create(bind, checkfirst=True)
    calendar_sync_job_status.create(bind, checkfirst=True)

    op.create_table(
        "calendar_connections",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("provider", calendar_provider, nullable=False),
        sa.Column("provider_account_id", sa.String(length=320), nullable=False),
        sa.Column("external_calendar_id", sa.String(length=512), nullable=True),
        sa.Column("access_token_enc", sa.Text(), nullable=True),
        sa.Column("refresh_token_enc", sa.Text(), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "scopes",
            postgresql.ARRAY(sa.String(length=255)),
            server_default=sa.text("'{}'::varchar[]"),
            nullable=False,
        ),
        sa.Column(
            "status",
            calendar_connection_status,
            server_default="ACTIVE",
            nullable=False,
        ),
        sa.Column(
            "sync_enabled",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
        sa.Column("last_synced_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "user_id",
            "provider",
            "provider_account_id",
            name="uq_calendar_connections_user_provider_account",
        ),
    )
    op.create_index(
        op.f("ix_calendar_connections_user_id"),
        "calendar_connections",
        ["user_id"],
        unique=False,
    )
    op.create_index(
        "ix_calendar_connections_sync",
        "calendar_connections",
        ["status", "sync_enabled", "last_synced_at"],
        unique=False,
    )

    op.create_table(
        "calendar_event_links",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("connection_id", sa.Uuid(), nullable=False),
        sa.Column("agenda_item_id", sa.Uuid(), nullable=False),
        sa.Column("external_event_id", sa.String(length=512), nullable=True),
        sa.Column("ical_uid", sa.String(length=255), nullable=False),
        sa.Column("etag_or_change_key", sa.String(length=512), nullable=True),
        sa.Column(
            "sync_state",
            calendar_link_state,
            server_default="SYNCED",
            nullable=False,
        ),
        sa.Column("last_synced_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["agenda_item_id"],
            ["agenda_items.id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["connection_id"],
            ["calendar_connections.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "connection_id",
            "agenda_item_id",
            name="uq_calendar_event_links_connection_item",
        ),
    )
    op.create_index(
        op.f("ix_calendar_event_links_agenda_item_id"),
        "calendar_event_links",
        ["agenda_item_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_calendar_event_links_connection_id"),
        "calendar_event_links",
        ["connection_id"],
        unique=False,
    )

    op.create_table(
        "calendar_sync_jobs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("connection_id", sa.Uuid(), nullable=False),
        sa.Column(
            "status",
            calendar_sync_job_status,
            server_default="PENDING",
            nullable=False,
        ),
        sa.Column(
            "attempts",
            sa.Integer(),
            server_default="0",
            nullable=False,
        ),
        sa.Column("run_after", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_error", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["connection_id"],
            ["calendar_connections.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_calendar_sync_jobs_connection_id"),
        "calendar_sync_jobs",
        ["connection_id"],
        unique=False,
    )
    op.create_index(
        "ix_calendar_sync_jobs_due",
        "calendar_sync_jobs",
        ["status", "run_after"],
        unique=False,
    )

    op.create_table(
        "calendar_oauth_states",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("provider", calendar_provider, nullable=False),
        sa.Column("state_hash", sa.String(length=64), nullable=False),
        sa.Column("code_verifier_enc", sa.Text(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("consumed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("state_hash"),
    )
    op.create_index(
        op.f("ix_calendar_oauth_states_user_id"),
        "calendar_oauth_states",
        ["user_id"],
        unique=False,
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(
        op.f("ix_calendar_oauth_states_user_id"),
        table_name="calendar_oauth_states",
    )
    op.drop_table("calendar_oauth_states")

    op.drop_index("ix_calendar_sync_jobs_due", table_name="calendar_sync_jobs")
    op.drop_index(
        op.f("ix_calendar_sync_jobs_connection_id"),
        table_name="calendar_sync_jobs",
    )
    op.drop_table("calendar_sync_jobs")

    op.drop_index(
        op.f("ix_calendar_event_links_connection_id"),
        table_name="calendar_event_links",
    )
    op.drop_index(
        op.f("ix_calendar_event_links_agenda_item_id"),
        table_name="calendar_event_links",
    )
    op.drop_table("calendar_event_links")

    op.drop_index(
        "ix_calendar_connections_sync",
        table_name="calendar_connections",
    )
    op.drop_index(
        op.f("ix_calendar_connections_user_id"),
        table_name="calendar_connections",
    )
    op.drop_table("calendar_connections")

    bind = op.get_bind()
    calendar_sync_job_status.drop(bind, checkfirst=True)
    calendar_link_state.drop(bind, checkfirst=True)
    calendar_connection_status.drop(bind, checkfirst=True)
    calendar_provider.drop(bind, checkfirst=True)
