"""Queries for the public event program."""

from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.agenda.enums import SessionStatus
from app.agenda.models import AgendaItem, Session, SessionSpeaker, TimeSlot


async def list_public_agenda(session: AsyncSession, event_id: UUID) -> Sequence[AgendaItem]:
    statement = (
        select(AgendaItem)
        .join(TimeSlot, TimeSlot.agenda_item_id == AgendaItem.id)
        .outerjoin(Session, Session.agenda_item_id == AgendaItem.id)
        .options(
            selectinload(AgendaItem.time_slot),
            selectinload(AgendaItem.session).selectinload(Session.room),
            selectinload(AgendaItem.session).selectinload(Session.track),
            selectinload(AgendaItem.session)
            .selectinload(Session.speaker_links)
            .selectinload(SessionSpeaker.speaker),
        )
        .where(AgendaItem.event_id == event_id)
        .where(or_(Session.agenda_item_id.is_(None), Session.status != SessionStatus.DRAFT))
        .order_by(TimeSlot.start_at.asc(), AgendaItem.order.asc(), AgendaItem.id.asc())
    )
    return (await session.scalars(statement)).all()
