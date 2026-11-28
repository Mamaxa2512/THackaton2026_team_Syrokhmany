"""Pydantic schemas for participation."""

from datetime import date, datetime
from uuid import UUID

from pydantic import Field

from app.agenda.schemas import AgendaItemRead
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


class PlanConflictRead(CamelModel):
    agenda_item_id: UUID
    title: str
    start_at: datetime
    end_at: datetime


class AgendaSelectionRead(CamelModel):
    id: UUID
    event_id: UUID
    agenda_item_id: UUID
    created_at: datetime
    item: AgendaItemRead
    conflicts: list[PlanConflictRead] = Field(default_factory=list)


class AgendaPlanDayRead(CamelModel):
    date: date
    items: list[AgendaSelectionRead]


class AgendaPlanRead(CamelModel):
    event_id: UUID
    timezone: str
    days: list[AgendaPlanDayRead]
