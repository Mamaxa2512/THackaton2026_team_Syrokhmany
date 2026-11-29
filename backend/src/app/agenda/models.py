"""SQLAlchemy models: `AgendaItem`, `Session`, `TimeSlot`, `Track`, `Speaker`."""

from datetime import datetime
from typing import TYPE_CHECKING, Any
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.agenda.enums import AgendaItemType, SessionFormat, SessionStatus, SpeakerRole
from app.core.db_types import language_enum
from app.core.enums import Language
from app.db.base import Base

if TYPE_CHECKING:
    from app.events.models import Room


class Track(Base):
    """A thematic track of an event."""

    __tablename__ = "tracks"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    event_id: Mapped[UUID] = mapped_column(
        ForeignKey("events.id", ondelete="CASCADE"),
        index=True,
    )
    name: Mapped[str] = mapped_column(String(100))
    color: Mapped[str] = mapped_column(String(20), default="#0F766E")


class Speaker(Base):
    """A person speaking at one or more sessions."""

    __tablename__ = "speakers"
    __table_args__ = (UniqueConstraint("email", name="uq_speakers_email"),)

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(String(200))
    email: Mapped[str | None] = mapped_column(String(320), nullable=True)
    bio: Mapped[str | None] = mapped_column(Text, nullable=True)
    company: Mapped[str | None] = mapped_column(String(200), nullable=True)
    links: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)


class AgendaItem(Base):
    """One entry of an event's program."""

    __tablename__ = "agenda_items"
    __table_args__ = (Index("ix_agenda_items_event_order", "event_id", "order"),)

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    event_id: Mapped[UUID] = mapped_column(
        ForeignKey("events.id", ondelete="CASCADE"),
        index=True,
    )
    title: Mapped[str] = mapped_column(String(200))
    type: Mapped[AgendaItemType] = mapped_column(
        Enum(
            AgendaItemType,
            name="agenda_item_type",
            values_callable=lambda enum: [item.value for item in enum],
        ),
    )
    order: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"))

    time_slot: Mapped[TimeSlot] = relationship(
        back_populates="agenda_item",
        cascade="all, delete-orphan",
        single_parent=True,
        lazy="raise",
    )
    session: Mapped[Session | None] = relationship(
        back_populates="agenda_item",
        cascade="all, delete-orphan",
        single_parent=True,
        uselist=False,
        lazy="raise",
    )


class TimeSlot(Base):
    """When an agenda item takes place."""

    __tablename__ = "time_slots"
    __table_args__ = (CheckConstraint("end_at > start_at", name="ck_time_slots_range"),)

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    agenda_item_id: Mapped[UUID] = mapped_column(
        ForeignKey("agenda_items.id", ondelete="CASCADE"),
        unique=True,
    )
    start_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    end_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    timezone: Mapped[str] = mapped_column(String(64))

    agenda_item: Mapped[AgendaItem] = relationship(back_populates="time_slot", lazy="raise")


class Session(Base):
    """Session details for an `AgendaItem` of type `SESSION`."""

    __tablename__ = "sessions"

    agenda_item_id: Mapped[UUID] = mapped_column(
        ForeignKey("agenda_items.id", ondelete="CASCADE"),
        primary_key=True,
    )
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    speech_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    format: Mapped[SessionFormat] = mapped_column(
        Enum(
            SessionFormat,
            name="session_format",
            values_callable=lambda enum: [item.value for item in enum],
        ),
        default=SessionFormat.TALK,
        server_default=SessionFormat.TALK.value,
    )
    status: Mapped[SessionStatus] = mapped_column(
        Enum(
            SessionStatus,
            name="session_status",
            values_callable=lambda enum: [item.value for item in enum],
        ),
        default=SessionStatus.SCHEDULED,
        server_default=SessionStatus.SCHEDULED.value,
    )
    language: Mapped[Language] = mapped_column(
        language_enum,
        default=Language.EN,
        server_default=Language.EN.value,
    )
    online_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    room_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("rooms.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    track_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("tracks.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )

    agenda_item: Mapped[AgendaItem] = relationship(back_populates="session", lazy="raise")
    room: Mapped[Room | None] = relationship(lazy="raise")
    track: Mapped[Track | None] = relationship(lazy="raise")
    speaker_links: Mapped[list[SessionSpeaker]] = relationship(
        back_populates="session",
        cascade="all, delete-orphan",
        lazy="raise",
    )


class SessionSpeaker(Base):
    """A speaker attached to a session, with the role they play there."""

    __tablename__ = "session_speakers"

    session_id: Mapped[UUID] = mapped_column(
        ForeignKey("sessions.agenda_item_id", ondelete="CASCADE"),
        primary_key=True,
    )
    speaker_id: Mapped[UUID] = mapped_column(
        ForeignKey("speakers.id", ondelete="CASCADE"),
        primary_key=True,
        index=True,
    )
    role: Mapped[SpeakerRole] = mapped_column(
        Enum(
            SpeakerRole,
            name="speaker_role",
            values_callable=lambda enum: [item.value for item in enum],
        ),
        default=SpeakerRole.SPEAKER,
        server_default=SpeakerRole.SPEAKER.value,
    )

    session: Mapped[Session] = relationship(back_populates="speaker_links", lazy="raise")
    speaker: Mapped[Speaker] = relationship(lazy="raise")
