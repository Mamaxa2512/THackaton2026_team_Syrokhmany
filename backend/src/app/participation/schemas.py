"""Pydantic schemas for participation."""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal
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


class RegistrationCheckInRequest(CamelModel):
    registration_id: UUID | None = None
    pass_code: str | None = Field(default=None, min_length=1, max_length=64)

    @model_validator(mode="after")
    def require_registration_selector(self) -> RegistrationCheckInRequest:
        if self.registration_id is None and self.pass_code is None:
            raise ValueError("Provide a registration ID or pass code")
        if self.registration_id is not None and self.pass_code is not None:
            try:
                pass_code_id = UUID(self.pass_code)
            except ValueError as exc:
                raise ValueError("Pass code does not match the registration ID") from exc
            if pass_code_id != self.registration_id:
                raise ValueError("Pass code does not match the registration ID")
        return self


class RegistrationCheckInResult(CamelModel):
    record: RegistrationAttendeeRead
    already_checked_in: bool


class EventFeedbackWrite(CamelModel):
    overall_rating: int = Field(ge=1, le=5)
    organizer_rating: int = Field(ge=1, le=5)
    venue_rating: Literal["GOOD", "OK", "POOR"] | None = None
    session_ratings: dict[UUID, int] = Field(default_factory=dict)
    comment: str | None = Field(default=None, max_length=2000)

    @field_validator("session_ratings")
    @classmethod
    def validate_session_ratings(cls, ratings: dict[UUID, int]) -> dict[UUID, int]:
        if any(rating < 1 or rating > 5 for rating in ratings.values()):
            raise ValueError("session ratings must be between 1 and 5")
        return ratings

    @field_validator("comment")
    @classmethod
    def normalize_comment(cls, comment: str | None) -> str | None:
        if comment is None:
            return None
        normalized = comment.strip()
        return normalized or None


class EventFeedbackRead(CamelModel):
    id: UUID
    event_id: UUID
    overall_rating: int
    organizer_rating: int
    venue_rating: Literal["GOOD", "OK", "POOR"] | None
    session_ratings: dict[UUID, int]
    comment: str | None
    submitted_at: datetime


class EventFeedbackSummary(CamelModel):
    event_id: UUID
    average_overall_rating: float | None
    overall_rating_count: int
    average_organizer_rating: float | None
    organizer_rating_count: int


class EventFeedbackItem(EventFeedbackRead):
    user_id: UUID
    name: str | None


class EventFeedbackList(CamelModel):
    items: list[EventFeedbackItem]
    total: int
    limit: int
    offset: int


class EventQuestionWrite(CamelModel):
    question: str = Field(min_length=1, max_length=2000)

    @field_validator("question")
    @classmethod
    def normalize_question(cls, question: str) -> str:
        normalized = question.strip()
        if not normalized:
            raise ValueError("Question cannot be blank")
        return normalized


class EventQuestionAnswerWrite(CamelModel):
    answer: str = Field(min_length=1, max_length=2000)

    @field_validator("answer")
    @classmethod
    def normalize_answer(cls, answer: str) -> str:
        normalized = answer.strip()
        if not normalized:
            raise ValueError("Answer cannot be blank")
        return normalized


class EventQuestionRead(CamelModel):
    id: UUID
    event_id: UUID
    question: str
    answer: str | None
    created_at: datetime
    answered_at: datetime | None


class EventQuestionManagerRead(EventQuestionRead):
    user_id: UUID
    user_name: str | None


class EventQuestionList(CamelModel):
    items: list[EventQuestionRead]
    total: int
    limit: int
    offset: int


class EventQuestionManagerList(CamelModel):
    items: list[EventQuestionManagerRead]
    total: int
    limit: int
    offset: int


class EventExpectationWrite(CamelModel):
    expectation: str = Field(min_length=1, max_length=2000)

    @field_validator("expectation")
    @classmethod
    def normalize_expectation(cls, expectation: str) -> str:
        normalized = expectation.strip()
        if not normalized:
            raise ValueError("Expectation cannot be blank")
        return normalized


class EventExpectationRead(CamelModel):
    id: UUID
    event_id: UUID
    expectation: str
    created_at: datetime
    updated_at: datetime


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
