"""add attendee pass codes, check-in and event feedback

Revision ID: d1a4c7e9f2b3
Revises: b3c8d1f42a97
Create Date: 2026-11-29 00:30:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "d1a4c7e9f2b3"
down_revision: str | Sequence[str] | None = "b3c8d1f42a97"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        "event_registrations",
        sa.Column("pass_code", sa.String(length=32), nullable=True),
    )
    op.execute(
        "UPDATE event_registrations "
        "SET pass_code = 'DT-' || upper(substr(replace(id::text, '-', ''), 1, 12)) "
        "WHERE pass_code IS NULL"
    )
    op.alter_column("event_registrations", "pass_code", nullable=False)
    op.create_unique_constraint(
        "uq_event_registrations_pass_code",
        "event_registrations",
        ["pass_code"],
    )

    op.create_table(
        "event_feedbacks",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("event_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("overall_rating", sa.Integer(), nullable=False),
        sa.Column("venue_rating", sa.Integer(), nullable=True),
        sa.Column("comment", sa.Text(), nullable=False),
        sa.Column(
            "submitted_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "overall_rating BETWEEN 1 AND 5",
            name="ck_event_feedbacks_overall_rating",
        ),
        sa.CheckConstraint(
            "venue_rating IS NULL OR venue_rating BETWEEN 1 AND 5",
            name="ck_event_feedbacks_venue_rating",
        ),
        sa.ForeignKeyConstraint(["event_id"], ["events.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("event_id", "user_id", name="uq_event_feedbacks_event_user"),
    )
    op.create_index(
        op.f("ix_event_feedbacks_event_id"),
        "event_feedbacks",
        ["event_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_event_feedbacks_user_id"),
        "event_feedbacks",
        ["user_id"],
        unique=False,
    )

    op.create_table(
        "feedback_session_ratings",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("feedback_id", sa.Uuid(), nullable=False),
        sa.Column("agenda_item_id", sa.Uuid(), nullable=False),
        sa.Column("rating", sa.Integer(), nullable=False),
        sa.CheckConstraint(
            "rating BETWEEN 1 AND 5",
            name="ck_feedback_session_ratings_rating",
        ),
        sa.ForeignKeyConstraint(["agenda_item_id"], ["agenda_items.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["feedback_id"], ["event_feedbacks.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "feedback_id",
            "agenda_item_id",
            name="uq_feedback_session_ratings_feedback_item",
        ),
    )
    op.create_index(
        op.f("ix_feedback_session_ratings_agenda_item_id"),
        "feedback_session_ratings",
        ["agenda_item_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_feedback_session_ratings_feedback_id"),
        "feedback_session_ratings",
        ["feedback_id"],
        unique=False,
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(
        op.f("ix_feedback_session_ratings_feedback_id"),
        table_name="feedback_session_ratings",
    )
    op.drop_index(
        op.f("ix_feedback_session_ratings_agenda_item_id"),
        table_name="feedback_session_ratings",
    )
    op.drop_table("feedback_session_ratings")

    op.drop_index(op.f("ix_event_feedbacks_user_id"), table_name="event_feedbacks")
    op.drop_index(op.f("ix_event_feedbacks_event_id"), table_name="event_feedbacks")
    op.drop_table("event_feedbacks")

    op.drop_constraint(
        "uq_event_registrations_pass_code",
        "event_registrations",
        type_="unique",
    )
    op.drop_column("event_registrations", "pass_code")
