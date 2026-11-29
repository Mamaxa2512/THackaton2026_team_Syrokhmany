"""Queries for the participation domain.

Only rows owned by this aggregate are queried here. Agenda items are loaded
through the agenda service so the dependency direction stays one-way.
"""

from collections.abc import Sequence
from datetime import datetime
from uuid import UUID

from sqlalchemy import ColumnElement, delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.participation.enums import RegistrationStatus
from app.participation.models import (
    AgendaSelection,
    EventFeedback,
    EventRegistration,
    FeedbackSessionRating,
)

ATTENDEE_STATUSES = (
    RegistrationStatus.CONFIRMED,
    RegistrationStatus.ATTENDED,
    RegistrationStatus.NO_SHOW,
)


class ParticipationRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_registration(
        self,
        *,
        event_id: UUID,
        user_id: UUID,
    ) -> EventRegistration | None:
        return await self._session.scalar(
            select(EventRegistration).where(
                EventRegistration.event_id == event_id,
                EventRegistration.user_id == user_id,
            )
        )

    async def create_registration(
        self,
        *,
        event_id: UUID,
        user_id: UUID,
        status: RegistrationStatus = RegistrationStatus.CONFIRMED,
    ) -> EventRegistration:
        registration = EventRegistration(
            event_id=event_id,
            user_id=user_id,
            status=status,
        )
        self._session.add(registration)
        await self._session.flush()
        return registration

    async def list_user_registrations(
        self,
        user_id: UUID,
        *,
        limit: int,
        offset: int,
    ) -> tuple[Sequence[EventRegistration], int]:
        conditions: list[ColumnElement[bool]] = [EventRegistration.user_id == user_id]
        total = await self._session.scalar(
            select(func.count()).select_from(EventRegistration).where(*conditions)
        )
        registrations = (
            await self._session.scalars(
                select(EventRegistration)
                .where(*conditions)
                .order_by(
                    EventRegistration.created_at.desc(),
                    EventRegistration.id.desc(),
                )
                .limit(limit)
                .offset(offset)
            )
        ).all()
        return registrations, total or 0

    async def list_event_registrations(
        self,
        event_id: UUID,
        *,
        limit: int,
        offset: int,
    ) -> tuple[Sequence[EventRegistration], int]:
        conditions: list[ColumnElement[bool]] = [
            EventRegistration.event_id == event_id,
            EventRegistration.status.in_(ATTENDEE_STATUSES),
        ]
        total = await self._session.scalar(
            select(func.count()).select_from(EventRegistration).where(*conditions)
        )
        registrations = (
            await self._session.scalars(
                select(EventRegistration)
                .where(*conditions)
                .order_by(
                    EventRegistration.created_at.asc(),
                    EventRegistration.id.asc(),
                )
                .limit(limit)
                .offset(offset)
            )
        ).all()
        return registrations, total or 0

    async def get_registration_by_id(
        self,
        *,
        event_id: UUID,
        registration_id: UUID,
    ) -> EventRegistration | None:
        return await self._session.scalar(
            select(EventRegistration).where(
                EventRegistration.event_id == event_id,
                EventRegistration.id == registration_id,
            )
        )

    async def get_registration_by_pass_code(
        self,
        *,
        event_id: UUID,
        pass_code: str,
    ) -> EventRegistration | None:
        return await self._session.scalar(
            select(EventRegistration).where(
                EventRegistration.event_id == event_id,
                EventRegistration.pass_code == pass_code,
            )
        )

    async def count_checked_in(self, event_id: UUID) -> int:
        """Count attendees already checked in, across the whole event."""
        total = await self._session.scalar(
            select(func.count())
            .select_from(EventRegistration)
            .where(
                EventRegistration.event_id == event_id,
                EventRegistration.status.in_(ATTENDEE_STATUSES),
                EventRegistration.checked_in_at.is_not(None),
            )
        )
        return total or 0

    async def list_user_feedback_event_ids(
        self,
        user_id: UUID,
        event_ids: Sequence[UUID],
    ) -> set[UUID]:
        """Return which of these events already have feedback from the user."""
        if not event_ids:
            return set()
        statement = select(EventFeedback.event_id).where(
            EventFeedback.user_id == user_id,
            EventFeedback.event_id.in_(event_ids),
        )
        return set((await self._session.scalars(statement)).all())

    async def list_active_registration_pairs(self) -> Sequence[tuple[UUID, UUID]]:
        """Return every (user_id, event_id) pair that may receive plan mail."""
        statement = (
            select(EventRegistration.user_id, EventRegistration.event_id)
            .where(
                EventRegistration.status.in_(
                    [
                        RegistrationStatus.CONFIRMED,
                        RegistrationStatus.ATTENDED,
                    ]
                )
            )
            .order_by(
                EventRegistration.user_id.asc(),
                EventRegistration.event_id.asc(),
            )
        )
        rows = (await self._session.execute(statement)).all()
        return [(row.user_id, row.event_id) for row in rows]

    async def list_registered_user_ids(
        self,
        event_id: UUID,
    ) -> Sequence[UUID]:
        return (
            await self._session.scalars(
                select(EventRegistration.user_id)
                .where(
                    EventRegistration.event_id == event_id,
                    EventRegistration.status.in_(
                        [
                            RegistrationStatus.CONFIRMED,
                            RegistrationStatus.ATTENDED,
                        ]
                    ),
                )
                .order_by(
                    EventRegistration.created_at.asc(),
                    EventRegistration.id.asc(),
                )
            )
        ).all()

    async def list_attendee_user_ids(
        self,
        event_id: UUID,
    ) -> Sequence[UUID]:
        """Return every user with a registration row for the event, any status."""
        return (
            await self._session.scalars(
                select(EventRegistration.user_id)
                .where(EventRegistration.event_id == event_id)
                .order_by(
                    EventRegistration.created_at.asc(),
                    EventRegistration.id.asc(),
                )
            )
        ).all()

    async def list_plan_selection_pairs(self) -> Sequence[tuple[UUID, UUID]]:
        """Return every (user_id, agenda_item_id) plan pair in a stable order."""
        statement = select(AgendaSelection.user_id, AgendaSelection.agenda_item_id).order_by(
            AgendaSelection.user_id.asc(),
            AgendaSelection.agenda_item_id.asc(),
        )
        rows = (await self._session.execute(statement)).all()
        return [(row.user_id, row.agenda_item_id) for row in rows]

    async def list_selected_agenda_item_ids(
        self,
        user_id: UUID,
    ) -> Sequence[UUID]:
        statement = (
            select(AgendaSelection.agenda_item_id)
            .where(AgendaSelection.user_id == user_id)
            .order_by(AgendaSelection.created_at.asc(), AgendaSelection.id.asc())
        )
        return (await self._session.scalars(statement)).all()

    async def get_selection(
        self,
        *,
        user_id: UUID,
        agenda_item_id: UUID,
    ) -> AgendaSelection | None:
        return await self._session.scalar(
            select(AgendaSelection).where(
                AgendaSelection.user_id == user_id,
                AgendaSelection.agenda_item_id == agenda_item_id,
            )
        )

    async def create_selection(
        self,
        *,
        user_id: UUID,
        agenda_item_id: UUID,
    ) -> AgendaSelection:
        selection = AgendaSelection(
            user_id=user_id,
            agenda_item_id=agenda_item_id,
        )
        self._session.add(selection)
        await self._session.flush()
        return selection

    async def delete_selection(
        self,
        *,
        user_id: UUID,
        agenda_item_id: UUID,
    ) -> None:
        await self._session.execute(
            delete(AgendaSelection).where(
                AgendaSelection.user_id == user_id,
                AgendaSelection.agenda_item_id == agenda_item_id,
            )
        )
        await self._session.flush()

    async def list_user_selections(
        self,
        user_id: UUID,
    ) -> Sequence[AgendaSelection]:
        statement = (
            select(AgendaSelection)
            .where(AgendaSelection.user_id == user_id)
            .order_by(AgendaSelection.created_at.asc(), AgendaSelection.id.asc())
        )
        return (await self._session.scalars(statement)).all()

    async def get_feedback(
        self,
        *,
        event_id: UUID,
        user_id: UUID,
    ) -> EventFeedback | None:
        return await self._session.scalar(
            select(EventFeedback).where(
                EventFeedback.event_id == event_id,
                EventFeedback.user_id == user_id,
            )
        )

    async def create_feedback(
        self,
        *,
        event_id: UUID,
        user_id: UUID,
        overall_rating: int,
        venue_rating: int | None,
        comment: str,
        submitted_at: datetime,
    ) -> EventFeedback:
        feedback = EventFeedback(
            event_id=event_id,
            user_id=user_id,
            overall_rating=overall_rating,
            venue_rating=venue_rating,
            comment=comment,
            submitted_at=submitted_at,
        )
        self._session.add(feedback)
        await self._session.flush()
        return feedback

    async def list_feedback_ratings(
        self,
        feedback_id: UUID,
    ) -> Sequence[FeedbackSessionRating]:
        statement = (
            select(FeedbackSessionRating)
            .where(FeedbackSessionRating.feedback_id == feedback_id)
            .order_by(FeedbackSessionRating.agenda_item_id.asc())
        )
        return (await self._session.scalars(statement)).all()

    async def delete_feedback_ratings(self, feedback_id: UUID) -> None:
        await self._session.execute(
            delete(FeedbackSessionRating).where(FeedbackSessionRating.feedback_id == feedback_id)
        )
        await self._session.flush()

    async def create_feedback_ratings(
        self,
        feedback_id: UUID,
        ratings: Sequence[tuple[UUID, int]],
    ) -> None:
        self._session.add_all(
            [
                FeedbackSessionRating(
                    feedback_id=feedback_id,
                    agenda_item_id=agenda_item_id,
                    rating=rating,
                )
                for agenda_item_id, rating in ratings
            ]
        )
        await self._session.flush()
