"""SQLAlchemy models: `Event`, `Venue`, `Room`, `EventPerk`."""

from datetime import datetime
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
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
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.db_types import language_enum
from app.core.enums import Language
from app.db.base import Base
from app.events.enums import EventStatus, EventType, EventVisibility, PerkCategory

if TYPE_CHECKING:
    from app.organizers.models import Organizer


class Venue(Base):
    """A physical place that hosts events and contains rooms."""

    __tablename__ = "venues"
    __table_args__ = (UniqueConstraint("name", "address", name="uq_venues_name_address"),)

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(String(200))
    address: Mapped[str] = mapped_column(String(500), default="")

    events: Mapped[list[Event]] = relationship(back_populates="venue", lazy="raise")
    rooms: Mapped[list[Room]] = relationship(
        back_populates="venue",
        cascade="all, delete-orphan",
        lazy="raise",
    )


class Room(Base):
    """A room inside a venue."""

    __tablename__ = "rooms"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    venue_id: Mapped[UUID] = mapped_column(
        ForeignKey("venues.id", ondelete="CASCADE"),
        index=True,
    )
    name: Mapped[str] = mapped_column(String(200))
    floor: Mapped[str | None] = mapped_column(String(50), nullable=True)
    capacity: Mapped[int | None] = mapped_column(Integer, nullable=True)
    map_x: Mapped[float | None] = mapped_column(nullable=True)
    map_y: Mapped[float | None] = mapped_column(nullable=True)

    venue: Mapped[Venue] = relationship(back_populates="rooms", lazy="raise")


class Event(Base):
    """An event in the public catalog."""

    __tablename__ = "events"
    __table_args__ = (
        Index("ix_events_public_catalog", "status", "visibility", "start_at"),
        CheckConstraint("end_at > start_at", name="ck_events_time_range"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    slug: Mapped[str] = mapped_column(String(160), unique=True, index=True)
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text, default="")
    type: Mapped[EventType] = mapped_column(
        Enum(
            EventType, name="event_type", values_callable=lambda enum: [item.value for item in enum]
        ),
    )
    status: Mapped[EventStatus] = mapped_column(
        Enum(
            EventStatus,
            name="event_status",
            values_callable=lambda enum: [item.value for item in enum],
        ),
        default=EventStatus.DRAFT,
        server_default=EventStatus.DRAFT.value,
    )
    visibility: Mapped[EventVisibility] = mapped_column(
        Enum(
            EventVisibility,
            name="event_visibility",
            values_callable=lambda enum: [item.value for item in enum],
        ),
        default=EventVisibility.PRIVATE,
        server_default=EventVisibility.PRIVATE.value,
    )
    start_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    end_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    timezone: Mapped[str] = mapped_column(String(64))
    default_language: Mapped[Language] = mapped_column(
        language_enum,
        default=Language.EN,
        server_default=Language.EN.value,
    )
    registration_required: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        server_default=text("false"),
    )
    organizer_id: Mapped[UUID] = mapped_column(
        ForeignKey("organizers.id", ondelete="RESTRICT"),
        index=True,
    )
    created_by_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        index=True,
    )
    venue_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("venues.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )

    # The target is imported only for type checking; SQLAlchemy resolves the
    # string name through its registry at runtime.
    organizer: Mapped["Organizer"] = relationship("Organizer", lazy="raise")  # noqa: UP037
    venue: Mapped[Venue | None] = relationship(back_populates="events", lazy="raise")


class EventPerk(Base):
    """A read-only on-site perk: merch, drinks, food or a service."""

    __tablename__ = "event_perks"
    __table_args__ = (Index("ix_event_perks_public", "event_id", "is_active", "position"),)

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    event_id: Mapped[UUID] = mapped_column(
        ForeignKey("events.id", ondelete="CASCADE"),
        index=True,
    )
    category: Mapped[PerkCategory] = mapped_column(
        Enum(
            PerkCategory,
            name="perk_category",
            values_callable=lambda enum: [item.value for item in enum],
        ),
    )
    name: Mapped[str] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    image_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    sizes: Mapped[list[str] | None] = mapped_column(JSONB, nullable=True)
    note: Mapped[str | None] = mapped_column(String(500), nullable=True)
    location_note: Mapped[str | None] = mapped_column(String(500), nullable=True)
    available_from: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    available_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    position: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("true"))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
    )

    event: Mapped[Event] = relationship(lazy="raise")
