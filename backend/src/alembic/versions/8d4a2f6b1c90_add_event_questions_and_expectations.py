"""Add private event questions and attendee expectations.

Revision ID: 8d4a2f6b1c90
Revises: 5c8e3f1a9b72
Create Date: 2026-11-29 00:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "8d4a2f6b1c90"
down_revision: str | Sequence[str] | None = "5c8e3f1a9b72"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "event_questions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("event_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("question", sa.Text(), nullable=False),
        sa.Column("answer", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("answered_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "length(question) BETWEEN 1 AND 2000",
            name="ck_event_questions_question_length",
        ),
        sa.CheckConstraint(
            "answer IS NULL OR length(answer) BETWEEN 1 AND 2000",
            name="ck_event_questions_answer_length",
        ),
        sa.ForeignKeyConstraint(["event_id"], ["events.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_event_questions_event_id"),
        "event_questions",
        ["event_id"],
    )
    op.create_index(
        op.f("ix_event_questions_user_id"),
        "event_questions",
        ["user_id"],
    )

    op.create_table(
        "event_expectations",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("event_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("expectation", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "length(expectation) BETWEEN 1 AND 2000",
            name="ck_event_expectations_expectation_length",
        ),
        sa.ForeignKeyConstraint(["event_id"], ["events.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "event_id",
            "user_id",
            name="uq_event_expectations_event_user",
        ),
    )
    op.create_index(
        op.f("ix_event_expectations_event_id"),
        "event_expectations",
        ["event_id"],
    )
    op.create_index(
        op.f("ix_event_expectations_user_id"),
        "event_expectations",
        ["user_id"],
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_event_expectations_user_id"), table_name="event_expectations")
    op.drop_index(op.f("ix_event_expectations_event_id"), table_name="event_expectations")
    op.drop_table("event_expectations")
    op.drop_index(op.f("ix_event_questions_user_id"), table_name="event_questions")
    op.drop_index(op.f("ix_event_questions_event_id"), table_name="event_questions")
    op.drop_table("event_questions")
