"""Queries for the participation domain.

Only rows owned by this aggregate are queried here. Agenda items are loaded
through the agenda service so the dependency direction stays one-way.
"""

from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import ColumnElement, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.participation.enums import RegistrationStatus
from app.participation.models import AgendaSelection, EventRegistration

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
