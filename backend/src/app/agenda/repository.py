"""Queries for the public event program."""

from collections.abc import Sequence
from datetime import datetime
from uuid import UUID

from sqlalchemy import Select, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.agenda.enums import SessionStatus
from app.agenda.models import AgendaItem, Session, SessionSpeaker, TimeSlot


class AgendaRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    @staticmethod
    def _agenda_statement() -> Select[AgendaItem]:
        return (
            select(AgendaItem)
            .join(TimeSlot, TimeSlot.agenda_item_id == AgendaItem.id)
            .options(
                selectinload(AgendaItem.time_slot),
                selectinload(AgendaItem.session).selectinload(Session.room),
                selectinload(AgendaItem.session).selectinload(Session.track),
                selectinload(AgendaItem.session)
                .selectinload(Session.speaker_links)
                .selectinload(SessionSpeaker.speaker),
            )
        )

    async def list_public_agenda(self, event_id: UUID) -> Sequence[AgendaItem]:
        statement = (
            self._agenda_statement()
            .outerjoin(Session, Session.agenda_item_id == AgendaItem.id)
            .where(AgendaItem.event_id == event_id)
            .where(
                or_(
                    Session.agenda_item_id.is_(None),
                    Session.status != SessionStatus.DRAFT,
                )
            )
            .order_by(
                TimeSlot.start_at.asc(),
                AgendaItem.order.asc(),
                AgendaItem.id.asc(),
            )
        )
        return (await self._session.scalars(statement)).all()

    async def list_agenda_by_ids(
        self,
        *,
        event_id: UUID,
        item_ids: Sequence[UUID],
        start_at: datetime | None = None,
        end_at: datetime | None = None,
    ) -> Sequence[AgendaItem]:
        if not item_ids:
            return []

        statement = self._agenda_statement().where(
            AgendaItem.event_id == event_id,
            AgendaItem.id.in_(item_ids),
        )
        if start_at is not None:
            statement = statement.where(TimeSlot.start_at >= start_at)
        if end_at is not None:
            statement = statement.where(TimeSlot.start_at < end_at)
        statement = statement.order_by(
            TimeSlot.start_at.asc(),
            AgendaItem.order.asc(),
            AgendaItem.id.asc(),
        )
        return (await self._session.scalars(statement)).all()

    async def list_agenda_items_by_ids(
        self,
        item_ids: Sequence[UUID],
    ) -> Sequence[AgendaItem]:
        """Load selected items across all events, for calendar sync."""
        if not item_ids:
            return []

        statement = (
            self._agenda_statement()
            .where(AgendaItem.id.in_(item_ids))
            .order_by(
                TimeSlot.start_at.asc(),
                AgendaItem.order.asc(),
                AgendaItem.id.asc(),
            )
        )
        return (await self._session.scalars(statement)).all()
