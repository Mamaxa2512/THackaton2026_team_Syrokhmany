"""Pydantic schemas for participation."""

from datetime import datetime
from uuid import UUID

from app.core.schemas import CamelModel
from app.events.schemas import EventSummary
from app.participation.enums import RegistrationStatus


class RegistrationRead(CamelModel):
    id: UUID
    event_id: UUID
    user_id: UUID
    status: RegistrationStatus
    created_at: datetime
    checked_in_at: datetime | None


class MyRegistrationRead(RegistrationRead):
    """A registration together with the event it belongs to."""

    event: EventSummary


class MyRegistrationList(CamelModel):
    items: list[MyRegistrationRead]
    total: int
    limit: int
    offset: int


class RegistrationAttendeeRead(CamelModel):
    """The part of a registration that event staff may see."""

    registration_id: UUID
    user_id: UUID
    name: str | None
    status: RegistrationStatus
    created_at: datetime
    checked_in_at: datetime | None


class RegistrationAttendeeList(CamelModel):
    items: list[RegistrationAttendeeRead]
    total: int
    limit: int
    offset: int
