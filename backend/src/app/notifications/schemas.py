"""Pydantic schemas for event announcements and the attendee updates feed."""

from datetime import datetime
from typing import Literal, Self
from uuid import UUID

from pydantic import Field, model_validator

from app.core.schemas import CamelModel
from app.notifications.enums import AnnouncementAudience


class AnnouncementCreate(CamelModel):
    audience: AnnouncementAudience
    channel: Literal["ANNOUNCEMENT"] = "ANNOUNCEMENT"
    title: str | None = Field(default=None, max_length=200)
    body: str = Field(min_length=1, max_length=5000)
    send_email: bool = True
    send_web_push: bool = True

    @model_validator(mode="after")
    def require_a_channel(self) -> Self:
        if not (self.send_email or self.send_web_push):
            raise ValueError("sendEmail or sendWebPush must be true")
        return self


class AnnouncementRead(CamelModel):
    id: UUID
    sent_at: datetime
    recipient_count: int


class EventUpdateRead(CamelModel):
    id: UUID
    event_id: UUID
    channel: Literal["ANNOUNCEMENT"] = "ANNOUNCEMENT"
    title: str
    body: str
    sent_at: datetime


class EventUpdateList(CamelModel):
    items: list[EventUpdateRead]
    total: int
    limit: int
    offset: int
