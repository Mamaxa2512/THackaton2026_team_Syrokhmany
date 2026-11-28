"""Pydantic schemas for the public event catalog."""

from datetime import datetime
from uuid import UUID

from app.core.enums import Language
from app.core.schemas import CamelModel
from app.events.enums import EventStatus, EventType, EventVisibility, PerkCategory


class VenueRead(CamelModel):
    id: UUID
    name: str
    address: str


class EventSummary(CamelModel):
    id: UUID
    slug: str
    title: str
    description: str
    type: EventType
    status: EventStatus
    visibility: EventVisibility
    start_at: datetime
    end_at: datetime
    timezone: str
    default_language: Language
    registration_required: bool
    venue: VenueRead | None


class EventList(CamelModel):
    items: list[EventSummary]
    total: int
    limit: int
    offset: int


class EventPerkRead(CamelModel):
    id: UUID
    category: PerkCategory
    name: str
    description: str | None
    image_url: str | None
    sizes: list[str] | None
    note: str | None
    location_note: str | None
    available_from: datetime | None
    available_until: datetime | None
    position: int
    is_active: bool


class PublicEvent(EventSummary):
    """An event with everything the public event page can show."""

    perks: list[EventPerkRead]
