"""Pydantic schemas for calendar connections and sync requests."""

from datetime import datetime
from uuid import UUID

from pydantic import field_validator

from app.calendars.enums import CalendarConnectionStatus, CalendarProviderName
from app.core.schemas import CamelModel


class CalendarConnectionCreate(CamelModel):
    provider: CalendarProviderName

    @field_validator("provider", mode="before")
    @classmethod
    def normalize_provider(cls, value: object) -> object:
        return value.upper() if isinstance(value, str) else value


class CalendarConnectionUpdate(CamelModel):
    sync_enabled: bool


class CalendarConnectionRead(CamelModel):
    """Public view of a connection. Tokens are never part of this model."""

    id: UUID
    provider: CalendarProviderName
    account: str
    status: CalendarConnectionStatus
    sync_enabled: bool
    last_synced_at: datetime | None
    created_at: datetime
    missing_event_count: int = 0


class CalendarAuthorization(CamelModel):
    authorization_url: str


class CalendarSyncCreate(CamelModel):
    connection_id: UUID


class CalendarSyncAccepted(CamelModel):
    job_id: UUID
