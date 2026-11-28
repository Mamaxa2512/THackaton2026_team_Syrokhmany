"""Add private event feedback and ratings.

Revision ID: 5c8e3f1a9b72
Revises: 4d7e9a1b3c55
Create Date: 2026-12-01 00:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "5c8e3f1a9b72"
down_revision: str | Sequence[str] | None = "4d7e9a1b3c55"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "event_feedback",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("event_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("overall_rating", sa.Integer(), nullable=False),
        sa.Column("organizer_rating", sa.Integer(), nullable=False),
        sa.Column("venue_rating", sa.String(length=10), nullable=True),
        sa.Column(
            "session_ratings",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "overall_rating BETWEEN 1 AND 5",
            name="ck_event_feedback_overall_rating",
        ),
        sa.CheckConstraint(
            "organizer_rating BETWEEN 1 AND 5",
            name="ck_event_feedback_organizer_rating",
        ),
        sa.CheckConstraint(
            "venue_rating IS NULL OR venue_rating IN ('GOOD', 'OK', 'POOR')",
            name="ck_event_feedback_venue_rating",
        ),
        sa.ForeignKeyConstraint(["event_id"], ["events.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("event_id", "user_id", name="uq_event_feedback_event_user"),
    )
    op.create_index(op.f("ix_event_feedback_event_id"), "event_feedback", ["event_id"])
    op.create_index(op.f("ix_event_feedback_user_id"), "event_feedback", ["user_id"])


def downgrade() -> None:
    op.drop_index(op.f("ix_event_feedback_user_id"), table_name="event_feedback")
    op.drop_index(op.f("ix_event_feedback_event_id"), table_name="event_feedback")
    op.drop_table("event_feedback")
