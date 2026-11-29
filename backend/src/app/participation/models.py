"""SQLAlchemy models: registrations, plan selections and post-event feedback."""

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
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.participation.enums import RegistrationStatus


class EventRegistration(Base):
    """An attendee's registration for one event."""

    __tablename__ = "event_registrations"
    __table_args__ = (
        UniqueConstraint("event_id", "user_id", name="uq_event_registrations_event_user"),
        UniqueConstraint("pass_code", name="uq_event_registrations_pass_code"),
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
    pass_code: Mapped[str] = mapped_column(
        String(32),
        default=lambda: f"DT-{uuid4().hex[:12].upper()}",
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
    """One attendee's post-event feedback for one event."""

    __tablename__ = "event_feedbacks"
    __table_args__ = (
        UniqueConstraint("event_id", "user_id", name="uq_event_feedbacks_event_user"),
        CheckConstraint(
            "overall_rating BETWEEN 1 AND 5",
            name="ck_event_feedbacks_overall_rating",
        ),
        CheckConstraint(
            "venue_rating IS NULL OR venue_rating BETWEEN 1 AND 5",
            name="ck_event_feedbacks_venue_rating",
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
    venue_rating: Mapped[int | None] = mapped_column(Integer, nullable=True)
    comment: Mapped[str] = mapped_column(Text, default="")
    submitted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        server_default=func.now(),
    )


class FeedbackSessionRating(Base):
    """A rating of one agenda item inside a feedback submission."""

    __tablename__ = "feedback_session_ratings"
    __table_args__ = (
        UniqueConstraint(
            "feedback_id",
            "agenda_item_id",
            name="uq_feedback_session_ratings_feedback_item",
        ),
        CheckConstraint("rating BETWEEN 1 AND 5", name="ck_feedback_session_ratings_rating"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    feedback_id: Mapped[UUID] = mapped_column(
        ForeignKey("event_feedbacks.id", ondelete="CASCADE"),
        index=True,
    )
    agenda_item_id: Mapped[UUID] = mapped_column(
        ForeignKey("agenda_items.id", ondelete="CASCADE"),
        index=True,
    )
    rating: Mapped[int] = mapped_column(Integer)
