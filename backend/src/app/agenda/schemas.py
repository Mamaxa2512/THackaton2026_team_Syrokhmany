"""Pydantic schemas for the public program and its management."""

from datetime import datetime
from typing import Any, Self
from uuid import UUID

from pydantic import AwareDatetime, Field, field_validator, model_validator

from app.agenda.enums import AgendaItemType, SessionFormat, SessionStatus, SpeakerRole
from app.core.enums import Language
from app.core.schemas import CamelModel
from app.events.schemas import PublicEvent, RoomRead, ensure_iana_timezone


class TimeSlotRead(CamelModel):
    start_at: datetime
    end_at: datetime
    timezone: str


class TimeSlotWrite(CamelModel):
    start_at: AwareDatetime
    end_at: AwareDatetime
    timezone: str | None = Field(default=None, min_length=1, max_length=64)

    @field_validator("timezone")
    @classmethod
    def validate_timezone(cls, value: str | None) -> str | None:
        return ensure_iana_timezone(value) if value is not None else None

    @model_validator(mode="after")
    def validate_range(self) -> Self:
        if self.end_at <= self.start_at:
            raise ValueError("endAt must be after startAt")
        return self


class TimeSlotUpdate(CamelModel):
    start_at: AwareDatetime | None = None
    end_at: AwareDatetime | None = None
    timezone: str | None = Field(default=None, min_length=1, max_length=64)

    @field_validator("timezone")
    @classmethod
    def validate_timezone(cls, value: str | None) -> str | None:
        return ensure_iana_timezone(value) if value is not None else None


class TrackRead(CamelModel):
    id: UUID
    name: str
    color: str


class TrackCreate(CamelModel):
    name: str = Field(min_length=1, max_length=100, pattern=r"\S")
    color: str = Field(default="#3B82F6", pattern=r"^#[0-9A-Fa-f]{6}$")


class SpeakerRead(CamelModel):
    id: UUID
    name: str
    bio: str | None
    company: str | None
    links: dict[str, Any] | None


class SpeakerCreate(CamelModel):
    name: str = Field(min_length=1, max_length=200, pattern=r"\S")
    bio: str | None = Field(default=None, max_length=10000)
    company: str | None = Field(default=None, max_length=200)
    links: dict[str, str] | None = None


class SpeakerAssignment(CamelModel):
    speaker: SpeakerRead
    role: SpeakerRole


class SpeakerAssignmentWrite(CamelModel):
    role: SpeakerRole = SpeakerRole.SPEAKER


class AgendaItemRead(CamelModel):
    id: UUID
    event_id: UUID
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


class SessionCreate(CamelModel):
    description: str | None = Field(default=None, max_length=10000)
    format: SessionFormat | None = None
    status: SessionStatus | None = None
    language: Language | None = None
    online_url: str | None = Field(default=None, max_length=500)
    room_id: UUID | None = None
    track_id: UUID | None = None


class SessionUpdate(CamelModel):
    description: str | None = Field(default=None, max_length=10000)
    format: SessionFormat | None = None
    status: SessionStatus | None = None
    language: Language | None = None
    online_url: str | None = Field(default=None, max_length=500)
    room_id: UUID | None = None
    track_id: UUID | None = None


class AgendaItemCreate(CamelModel):
    title: str = Field(min_length=1, max_length=200, pattern=r"\S")
    type: AgendaItemType
    order: int = Field(default=0, ge=0)
    time_slot: TimeSlotWrite
    session: SessionCreate | None = None

    @model_validator(mode="after")
    def validate_time_range(self) -> Self:
        if self.time_slot.end_at <= self.time_slot.start_at:
            raise ValueError("endAt must be after startAt")
        return self


class AgendaItemUpdate(CamelModel):
    title: str | None = Field(default=None, min_length=1, max_length=200, pattern=r"\S")
    order: int | None = Field(default=None, ge=0)
    time_slot: TimeSlotUpdate | None = None


class AgendaItemList(CamelModel):
    items: list[AgendaItemRead]
    total: int
    limit: int
    offset: int


class PublicEventDetail(PublicEvent):
    agenda: list[AgendaItemRead]
