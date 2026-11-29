"""Queries for the participation domain.

Only rows owned by this aggregate are queried here. Agenda items are loaded
through the agenda service so the dependency direction stays one-way.
"""

from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import ColumnElement, delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.participation.enums import RegistrationStatus
from app.participation.models import (
    AgendaSelection,
    EventExpectation,
    EventFeedback,
    EventQuestion,
    EventRegistration,
)

ATTENDEE_STATUSES = (
    RegistrationStatus.CONFIRMED,
    RegistrationStatus.ATTENDED,
    RegistrationStatus.NO_SHOW,
)


class ParticipationRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create_event_question(
        self,
        *,
        event_id: UUID,
        user_id: UUID,
        question: str,
    ) -> EventQuestion:
        record = EventQuestion(
            event_id=event_id,
            user_id=user_id,
            question=question,
        )
        self._session.add(record)
        await self._session.flush()
        return record

    async def get_event_question(
        self,
        *,
        event_id: UUID,
        question_id: UUID,
        lock: bool = False,
    ) -> EventQuestion | None:
        statement = select(EventQuestion).where(
            EventQuestion.event_id == event_id,
            EventQuestion.id == question_id,
        )
        if lock:
            statement = statement.with_for_update()
        return await self._session.scalar(statement.execution_options(populate_existing=True))

    async def list_event_questions(
        self,
        event_id: UUID,
        *,
        user_id: UUID | None,
        limit: int,
        offset: int,
    ) -> tuple[Sequence[EventQuestion], int]:
        conditions = [EventQuestion.event_id == event_id]
        if user_id is not None:
            conditions.append(EventQuestion.user_id == user_id)
        total = await self._session.scalar(
            select(func.count()).select_from(EventQuestion).where(*conditions)
        )
        items = (
            await self._session.scalars(
                select(EventQuestion)
                .where(*conditions)
                .order_by(EventQuestion.created_at.desc(), EventQuestion.id.desc())
                .limit(limit)
                .offset(offset)
            )
        ).all()
        return items, total or 0

    async def get_event_expectation(
        self,
        *,
        event_id: UUID,
        user_id: UUID,
        lock: bool = False,
    ) -> EventExpectation | None:
        statement = select(EventExpectation).where(
            EventExpectation.event_id == event_id,
            EventExpectation.user_id == user_id,
        )
        if lock:
            statement = statement.with_for_update()
        return await self._session.scalar(statement.execution_options(populate_existing=True))

    async def save_event_expectation(self, record: EventExpectation) -> None:
        self._session.add(record)
        await self._session.flush()

    async def get_event_feedback(
        self,
        *,
        event_id: UUID,
        user_id: UUID,
        lock: bool = False,
    ) -> EventFeedback | None:
        statement = select(EventFeedback).where(
            EventFeedback.event_id == event_id,
            EventFeedback.user_id == user_id,
        )
        if lock:
            statement = statement.with_for_update()
        return await self._session.scalar(statement.execution_options(populate_existing=True))

    async def save_event_feedback(self, feedback: EventFeedback) -> None:
        self._session.add(feedback)
        await self._session.flush()

    async def list_event_feedback(
        self,
        event_id: UUID,
        *,
        limit: int,
        offset: int,
    ) -> tuple[Sequence[EventFeedback], int]:
        total = await self._session.scalar(
            select(func.count())
            .select_from(EventFeedback)
            .where(EventFeedback.event_id == event_id)
        )
        items = (
            await self._session.scalars(
                select(EventFeedback)
                .where(EventFeedback.event_id == event_id)
                .order_by(EventFeedback.submitted_at.desc(), EventFeedback.id.desc())
                .limit(limit)
                .offset(offset)
            )
        ).all()
        return items, total or 0

    async def event_feedback_summary(
        self,
        event_id: UUID,
    ) -> tuple[float | None, int, float | None, int]:
        row = (
            await self._session.execute(
                select(
                    func.avg(EventFeedback.overall_rating),
                    func.count(EventFeedback.id),
                    func.avg(EventFeedback.organizer_rating),
                    func.count(EventFeedback.id),
                ).where(EventFeedback.event_id == event_id)
            )
        ).one()
        return (
            float(row[0]) if row[0] is not None else None,
            int(row[1] or 0),
            float(row[2]) if row[2] is not None else None,
            int(row[3] or 0),
        )

    async def feedback_event_ids_for_user(
        self,
        user_id: UUID,
        event_ids: Sequence[UUID],
    ) -> set[UUID]:
        if not event_ids:
            return set()
        return set(
            await self._session.scalars(
                select(EventFeedback.event_id).where(
                    EventFeedback.user_id == user_id,
                    EventFeedback.event_id.in_(event_ids),
                )
            )
        )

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

    async def get_registration_by_id(
        self,
        *,
        event_id: UUID,
        registration_id: UUID,
        lock: bool = False,
    ) -> EventRegistration | None:
        statement = select(EventRegistration).where(
            EventRegistration.event_id == event_id,
            EventRegistration.id == registration_id,
        )
        if lock:
            statement = statement.with_for_update()
        return await self._session.scalar(statement.execution_options(populate_existing=True))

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
    ) -> tuple[Sequence[EventRegistration], int, int]:
        conditions: list[ColumnElement[bool]] = [
            EventRegistration.event_id == event_id,
            EventRegistration.status.in_(ATTENDEE_STATUSES),
        ]
        total = await self._session.scalar(
            select(func.count()).select_from(EventRegistration).where(*conditions)
        )
        checked_in_count = await self._session.scalar(
            select(func.count())
            .select_from(EventRegistration)
            .where(*conditions, EventRegistration.checked_in_at.is_not(None))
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
        return registrations, total or 0, checked_in_count or 0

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

    async def list_user_ids_with_selections(
        self,
        agenda_item_ids: Sequence[UUID],
    ) -> Sequence[UUID]:
        if not agenda_item_ids:
            return []
        statement = (
            select(AgendaSelection.user_id)
            .where(AgendaSelection.agenda_item_id.in_(agenda_item_ids))
            .distinct()
            .order_by(AgendaSelection.user_id.asc())
        )
        return (await self._session.scalars(statement)).all()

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
