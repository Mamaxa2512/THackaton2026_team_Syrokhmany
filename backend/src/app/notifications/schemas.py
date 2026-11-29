"""API schemas for the event updates feed and organizer broadcasts."""

from datetime import datetime
from typing import Self
from uuid import UUID

from pydantic import Field, field_validator, model_validator

from app.core.schemas import CamelModel
from app.notifications.enums import EventUpdateAudience, EventUpdateChannel


class EventUpdateRead(CamelModel):
    id: UUID
    event_id: UUID
    channel: EventUpdateChannel
    title: str
    body: str
    sent_at: datetime


class EventUpdateList(CamelModel):
    items: list[EventUpdateRead]
    total: int
    limit: int
    offset: int


class EventUpdatePreferencesRead(CamelModel):
    event_id: UUID
    schedule_changes: bool = True
    reminders: bool = True
    announcements: bool = True
    partners_offers: bool = False


class EventUpdatePreferencesUpdate(CamelModel):
    schedule_changes: bool | None = None
    reminders: bool | None = None
    announcements: bool | None = None
    partners_offers: bool | None = None

    @model_validator(mode="after")
    def require_a_preference(self) -> Self:
        if not self.model_fields_set:
            raise ValueError("At least one preference must be provided")
        return self


class EventBroadcastWrite(CamelModel):
    audience: EventUpdateAudience
    body: str = Field(min_length=1, max_length=2000, pattern=r"\S")
    send_email: bool = True
    send_web_push: bool = True

    @field_validator("body")
    @classmethod
    def trim_body(cls, value: str) -> str:
        return value.strip()

    @model_validator(mode="after")
    def require_a_delivery_channel(self) -> Self:
        if not self.send_email and not self.send_web_push:
            raise ValueError("Select at least one delivery channel")
        return self


class EventBroadcastAccepted(EventUpdateRead):
    recipient_count: int
