"""Pydantic schemas for participation."""

from datetime import date, datetime
from typing import Self
from uuid import UUID

from pydantic import Field, field_validator, model_validator

from app.agenda.schemas import AgendaItemRead
from app.core.schemas import CamelModel
from app.events.schemas import EventSummary
from app.participation.enums import RegistrationStatus


class RegistrationRead(CamelModel):
    id: UUID
    event_id: UUID
    user_id: UUID
    pass_code: str
    status: RegistrationStatus
    created_at: datetime
    checked_in_at: datetime | None


class MyRegistrationRead(RegistrationRead):
    """A registration together with the event it belongs to."""

    event: EventSummary
    feedback_submitted: bool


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
    email: str
    pass_code: str
    status: RegistrationStatus
    created_at: datetime
    checked_in_at: datetime | None


class RegistrationAttendeeList(CamelModel):
    items: list[RegistrationAttendeeRead]
    total: int
    checked_in_count: int
    limit: int
    offset: int


class CheckInRequest(CamelModel):
    """Check in by scanned pass code or by manual registration id."""

    pass_code: str | None = Field(default=None, max_length=32)
    registration_id: UUID | None = None

    @field_validator("pass_code")
    @classmethod
    def normalize_pass_code(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return value.strip().upper() or None

    @model_validator(mode="after")
    def require_identifier(self) -> Self:
        if self.pass_code is None and self.registration_id is None:
            raise ValueError("passCode or registrationId is required")
        return self


class CheckInRead(CamelModel):
    registration_id: UUID
    user_id: UUID
    name: str | None
    email: str
    pass_code: str
    status: RegistrationStatus
    checked_in_at: datetime | None
    already_checked_in: bool


class FeedbackSessionRatingWrite(CamelModel):
    agenda_item_id: UUID
    rating: int = Field(ge=1, le=5)


class FeedbackSessionRatingRead(CamelModel):
    agenda_item_id: UUID
    rating: int


class FeedbackSubmit(CamelModel):
    overall_rating: int = Field(ge=1, le=5)
    venue_rating: int | None = Field(default=None, ge=1, le=5)
    session_ratings: list[FeedbackSessionRatingWrite] = Field(default_factory=list)
    comment: str = Field(default="", max_length=5000)

    @model_validator(mode="after")
    def require_unique_agenda_items(self) -> Self:
        item_ids = [rating.agenda_item_id for rating in self.session_ratings]
        if len(item_ids) != len(set(item_ids)):
            raise ValueError("each agenda item may be rated once")
        return self


class EventFeedbackRead(CamelModel):
    id: UUID
    event_id: UUID
    user_id: UUID
    overall_rating: int
    venue_rating: int | None
    session_ratings: list[FeedbackSessionRatingRead]
    comment: str
    submitted_at: datetime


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
