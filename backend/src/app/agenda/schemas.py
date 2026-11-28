"""Pydantic schemas for the public program of an event."""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import Field

from app.agenda.enums import AgendaItemType, SessionFormat, SessionStatus, SpeakerRole
from app.core.enums import Language
from app.core.schemas import CamelModel
from app.events.schemas import PublicEvent


class TimeSlotRead(CamelModel):
    start_at: datetime
    end_at: datetime
    timezone: str


class RoomRead(CamelModel):
    id: UUID
    name: str
    floor: str | None
    capacity: int | None
    map_x: float | None
    map_y: float | None


class TrackRead(CamelModel):
    id: UUID
    name: str
    color: str


class SpeakerRead(CamelModel):
    id: UUID
    name: str
    bio: str | None
    company: str | None
    links: dict[str, Any] | None


class SpeakerAssignment(CamelModel):
    speaker: SpeakerRead
    role: SpeakerRole


class AgendaItemRead(CamelModel):
    id: UUID
    title: str
    type: AgendaItemType
    order: int
    time_slot: TimeSlotRead
    description: str | None = None
    format: SessionFormat | None = None
    status: SessionStatus | None = None
    language: Language | None = None
    online_url: str | None = None
    room: RoomRead | None = None
    track: TrackRead | None = None
    speakers: list[SpeakerAssignment] = Field(default_factory=list)


class PublicEventDetail(PublicEvent):
    agenda: list[AgendaItemRead]
