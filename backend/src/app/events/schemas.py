"""Pydantic schemas for the event catalog, venues and management."""

from datetime import datetime
from typing import Self
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import AwareDatetime, Field, field_validator, model_validator

from app.core.enums import Language
from app.core.schemas import CamelModel
from app.events.enums import EventStatus, EventType, EventVisibility, PerkCategory
from app.organizers.schemas import OrganizerSummary

SLUG_PATTERN = r"^[a-z0-9]+(?:-[a-z0-9]+)*$"


def ensure_iana_timezone(value: str) -> str:
    """Reject strings that are not IANA time zone names."""
    try:
        ZoneInfo(value)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise ValueError("timezone must be a valid IANA zone") from exc
    return value


class VenueRead(CamelModel):
    id: UUID
    name: str
    address: str


class VenueCreate(CamelModel):
    name: str = Field(min_length=1, max_length=200, pattern=r"\S")
    address: str = Field(min_length=1, max_length=500, pattern=r"\S")

    @field_validator("name", "address")
    @classmethod
    def normalize_spaces(cls, value: str) -> str:
        return " ".join(value.split())


class VenueList(CamelModel):
    items: list[VenueRead]
    total: int
    limit: int
    offset: int


class RoomRead(CamelModel):
    id: UUID
    name: str
    floor: str | None
    capacity: int | None
    map_x: float | None
    map_y: float | None


class RoomCreate(CamelModel):
    name: str = Field(min_length=1, max_length=120, pattern=r"\S")
    floor: str | None = Field(default=None, max_length=50)
    capacity: int | None = Field(default=None, ge=0)
    map_x: float | None = None
    map_y: float | None = None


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
    organizer: OrganizerSummary
    venue: VenueRead | None


class EventCreate(CamelModel):
    slug: str | None = Field(
        default=None,
        min_length=1,
        max_length=160,
        pattern=SLUG_PATTERN,
    )
    title: str = Field(min_length=1, max_length=200, pattern=r"\S")
    description: str = Field(default="", max_length=10000)
    type: EventType
    visibility: EventVisibility = EventVisibility.PRIVATE
    start_at: AwareDatetime
    end_at: AwareDatetime
    timezone: str = Field(min_length=1, max_length=64)
    default_language: Language = Language.EN
    registration_required: bool = False
    venue_id: UUID | None = None

    @field_validator("timezone")
    @classmethod
    def validate_timezone(cls, value: str) -> str:
        return ensure_iana_timezone(value)

    @model_validator(mode="after")
    def validate_time_range(self) -> Self:
        if self.end_at <= self.start_at:
            raise ValueError("endAt must be after startAt")
        return self


class EventUpdate(CamelModel):
    slug: str | None = Field(
        default=None,
        min_length=1,
        max_length=160,
        pattern=SLUG_PATTERN,
    )
    title: str | None = Field(default=None, min_length=1, max_length=200, pattern=r"\S")
    description: str | None = Field(default=None, max_length=10000)
    type: EventType | None = None
    visibility: EventVisibility | None = None
    start_at: AwareDatetime | None = None
    end_at: AwareDatetime | None = None
    timezone: str | None = Field(default=None, min_length=1, max_length=64)
    default_language: Language | None = None
    registration_required: bool | None = None
    venue_id: UUID | None = None
    status: EventStatus | None = None

    @field_validator("timezone")
    @classmethod
    def validate_timezone(cls, value: str | None) -> str | None:
        return ensure_iana_timezone(value) if value is not None else None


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


class EventPerkCreate(CamelModel):
    category: PerkCategory
    name: str = Field(min_length=1, max_length=200, pattern=r"\S")
    description: str | None = Field(default=None, max_length=10000)
    image_url: str | None = Field(default=None, max_length=500)
    sizes: list[str] | None = None
    note: str | None = Field(default=None, max_length=500)
    location_note: str | None = Field(default=None, max_length=500)
    available_from: AwareDatetime | None = None
    available_until: AwareDatetime | None = None
    position: int = Field(default=0, ge=0)
    is_active: bool = True

    @model_validator(mode="after")
    def validate_availability_window(self) -> Self:
        if (
            self.available_from is not None
            and self.available_until is not None
            and self.available_until <= self.available_from
        ):
            raise ValueError("availableUntil must be after availableFrom")
        return self


class EventPerkUpdate(CamelModel):
    category: PerkCategory | None = None
    name: str | None = Field(default=None, min_length=1, max_length=200, pattern=r"\S")
    description: str | None = Field(default=None, max_length=10000)
    image_url: str | None = Field(default=None, max_length=500)
    sizes: list[str] | None = None
    note: str | None = Field(default=None, max_length=500)
    location_note: str | None = Field(default=None, max_length=500)
    available_from: AwareDatetime | None = None
    available_until: AwareDatetime | None = None
    position: int | None = Field(default=None, ge=0)
    is_active: bool | None = None


class EventPerkList(CamelModel):
    items: list[EventPerkRead]
    total: int
    limit: int
    offset: int


class PublicEvent(EventSummary):
    """An event with everything the public event page can show."""

    perks: list[EventPerkRead]
