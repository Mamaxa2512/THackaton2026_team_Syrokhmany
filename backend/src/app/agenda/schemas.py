"""Pydantic schemas for the public program and its management."""

from datetime import datetime
from typing import Any, Self
from uuid import UUID

from pydantic import AwareDatetime, EmailStr, Field, field_validator, model_validator

from app.agenda.enums import AgendaItemType, SessionFormat, SessionStatus, SpeakerRole
from app.core.enums import Language
from app.core.schemas import CamelModel
from app.events.schemas import PublicEvent, ensure_iana_timezone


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


class SpeakerCreate(CamelModel):
    name: str = Field(min_length=1, max_length=200, pattern=r"\S")
    bio: str | None = Field(default=None, max_length=10000)
    company: str | None = Field(default=None, max_length=200)
    links: dict[str, Any] | None = None

    @field_validator("name", "company")
    @classmethod
    def normalize_spaces(cls, value: str | None) -> str | None:
        return " ".join(value.split()) or None if value is not None else None

    @field_validator("bio")
    @classmethod
    def trim_bio(cls, value: str | None) -> str | None:
        return value.strip() or None if value is not None else None


class SpeakerUpdate(CamelModel):
    name: str | None = Field(default=None, min_length=1, max_length=200, pattern=r"\S")
    bio: str | None = Field(default=None, max_length=10000)
    company: str | None = Field(default=None, max_length=200)
    links: dict[str, Any] | None = None

    @field_validator("name", "company")
    @classmethod
    def normalize_spaces(cls, value: str | None) -> str | None:
        return " ".join(value.split()) or None if value is not None else None

    @field_validator("bio")
    @classmethod
    def trim_bio(cls, value: str | None) -> str | None:
        return value.strip() or None if value is not None else None

    @model_validator(mode="after")
    def validate_name_not_null(self) -> Self:
        if "name" in self.model_fields_set and self.name is None:
            raise ValueError("name cannot be null")
        return self


class SpeakerList(CamelModel):
    items: list[SpeakerRead]
    total: int
    limit: int
    offset: int


class SpeakerAssignment(CamelModel):
    speaker: SpeakerRead
    role: SpeakerRole


class SpeakerAssignmentWrite(CamelModel):
    role: SpeakerRole = SpeakerRole.SPEAKER


class SpeakerAssignmentCreate(CamelModel):
    name: str = Field(min_length=1, max_length=200, pattern=r"\S")
    email: EmailStr
    role: SpeakerRole = SpeakerRole.SPEAKER

    @field_validator("name")
    @classmethod
    def normalize_name(cls, value: str) -> str:
        return value.strip()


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


class EventSpeechRead(AgendaItemRead):
    speech_text: str | None = None


class EventSpeechList(CamelModel):
    items: list[EventSpeechRead]
    total: int
    limit: int
    offset: int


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
    speech_text: str | None = Field(default=None, max_length=100000)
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
