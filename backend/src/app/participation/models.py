"""SQLAlchemy models: `EventRegistration`, `AgendaSelection`."""

from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.participation.enums import RegistrationStatus


class EventRegistration(Base):
    """An attendee's registration for one event."""

    __tablename__ = "event_registrations"
    __table_args__ = (
        UniqueConstraint("event_id", "user_id", name="uq_event_registrations_event_user"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    event_id: Mapped[UUID] = mapped_column(
        ForeignKey("events.id", ondelete="CASCADE"),
        index=True,
    )
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
    )
    status: Mapped[RegistrationStatus] = mapped_column(
        Enum(
            RegistrationStatus,
            name="registration_status",
            values_callable=lambda enum: [item.value for item in enum],
        ),
        default=RegistrationStatus.CONFIRMED,
        server_default=RegistrationStatus.CONFIRMED.value,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        server_default=func.now(),
    )
    checked_in_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )


class AgendaSelection(Base):
    """A slot in an attendee's personal plan. Not a booking."""

    __tablename__ = "agenda_selections"
    __table_args__ = (
        UniqueConstraint("user_id", "agenda_item_id", name="uq_agenda_selections_user_item"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
    )
    agenda_item_id: Mapped[UUID] = mapped_column(
        ForeignKey("agenda_items.id", ondelete="CASCADE"),
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        server_default=func.now(),
    )


class EventFeedback(Base):
    """Private attendee feedback and event/organizer ratings."""

    __tablename__ = "event_feedback"
    __table_args__ = (
        UniqueConstraint("event_id", "user_id", name="uq_event_feedback_event_user"),
        CheckConstraint("overall_rating BETWEEN 1 AND 5", name="ck_event_feedback_overall_rating"),
        CheckConstraint(
            "organizer_rating BETWEEN 1 AND 5",
            name="ck_event_feedback_organizer_rating",
        ),
        CheckConstraint(
            "venue_rating IS NULL OR venue_rating IN ('GOOD', 'OK', 'POOR')",
            name="ck_event_feedback_venue_rating",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    event_id: Mapped[UUID] = mapped_column(
        ForeignKey("events.id", ondelete="CASCADE"),
        index=True,
    )
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
    )
    overall_rating: Mapped[int] = mapped_column(Integer)
    organizer_rating: Mapped[int] = mapped_column(Integer)
    venue_rating: Mapped[str | None] = mapped_column(String(10), nullable=True)
    session_ratings: Mapped[dict[str, int]] = mapped_column(
        JSONB,
        default=dict,
        server_default=text("'{}'::jsonb"),
    )
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class EventQuestion(Base):
    """A private attendee question and organizer response for one event."""

    __tablename__ = "event_questions"
    __table_args__ = (
        CheckConstraint(
            "length(question) BETWEEN 1 AND 2000",
            name="ck_event_questions_question_length",
        ),
        CheckConstraint(
            "answer IS NULL OR length(answer) BETWEEN 1 AND 2000",
            name="ck_event_questions_answer_length",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    event_id: Mapped[UUID] = mapped_column(
        ForeignKey("events.id", ondelete="CASCADE"),
        index=True,
    )
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
    )
    question: Mapped[str] = mapped_column(Text)
    answer: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        server_default=func.now(),
    )
    answered_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )


class EventExpectation(Base):
    """An attendee's private expectations for one event."""

    __tablename__ = "event_expectations"
    __table_args__ = (
        UniqueConstraint("event_id", "user_id", name="uq_event_expectations_event_user"),
        CheckConstraint(
            "length(expectation) BETWEEN 1 AND 2000",
            name="ck_event_expectations_expectation_length",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    event_id: Mapped[UUID] = mapped_column(
        ForeignKey("events.id", ondelete="CASCADE"),
        index=True,
    )
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
    )
    expectation: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        server_default=func.now(),
    )
