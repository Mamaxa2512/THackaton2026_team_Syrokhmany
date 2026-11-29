"""Queries for the public event program and its management."""

from collections.abc import Sequence
from datetime import datetime
from uuid import UUID

from sqlalchemy import Select, func, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload, selectinload

from app.agenda.enums import SessionFormat, SessionStatus
from app.agenda.models import (
    AgendaItem,
    Session,
    SessionSpeaker,
    Speaker,
    TimeSlot,
    Track,
)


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

    async def list_public_agenda_item_ids(self, event_id: UUID) -> Sequence[UUID]:
        statement = (
            select(AgendaItem.id)
            .join(TimeSlot, TimeSlot.agenda_item_id == AgendaItem.id)
            .outerjoin(Session, Session.agenda_item_id == AgendaItem.id)
            .where(AgendaItem.event_id == event_id)
            .where(
                or_(
                    Session.agenda_item_id.is_(None),
                    Session.status != SessionStatus.DRAFT,
                )
            )
            .order_by(AgendaItem.order.asc(), AgendaItem.id.asc())
        )
        return (await self._session.scalars(statement)).all()

    async def list_manage_agenda(
        self,
        event_id: UUID,
        *,
        limit: int,
        offset: int,
    ) -> tuple[Sequence[AgendaItem], int]:
        total = await self._session.scalar(
            select(func.count())
            .select_from(AgendaItem)
            .join(TimeSlot, TimeSlot.agenda_item_id == AgendaItem.id)
            .where(AgendaItem.event_id == event_id)
        )
        statement = (
            self._agenda_statement()
            .where(AgendaItem.event_id == event_id)
            .order_by(
                TimeSlot.start_at.asc(),
                AgendaItem.order.asc(),
                AgendaItem.id.asc(),
            )
            .limit(limit)
            .offset(offset)
        )
        items = (await self._session.scalars(statement)).all()
        return items, total or 0

    async def list_event_speeches(
        self,
        event_id: UUID,
        *,
        limit: int,
        offset: int,
    ) -> tuple[Sequence[AgendaItem], int]:
        has_speakers = (
            select(SessionSpeaker.session_id)
            .where(SessionSpeaker.session_id == AgendaItem.id)
            .exists()
        )
        filters = (
            AgendaItem.event_id == event_id,
            or_(Session.format == SessionFormat.TALK, has_speakers),
        )
        total = await self._session.scalar(
            select(func.count())
            .select_from(AgendaItem)
            .join(Session, Session.agenda_item_id == AgendaItem.id)
            .where(*filters)
        )
        statement = (
            self._agenda_statement()
            .join(Session, Session.agenda_item_id == AgendaItem.id)
            .where(*filters)
            .order_by(
                TimeSlot.start_at.asc(),
                AgendaItem.order.asc(),
                AgendaItem.id.asc(),
            )
            .limit(limit)
            .offset(offset)
        )
        items = (await self._session.scalars(statement)).all()
        return items, total or 0

    async def get_manage_item(self, event_id: UUID, item_id: UUID) -> AgendaItem | None:
        statement = (
            self._agenda_statement()
            .where(AgendaItem.event_id == event_id, AgendaItem.id == item_id)
            .execution_options(populate_existing=True)
        )
        return await self._session.scalar(statement)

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

    async def add_item(self, item: AgendaItem) -> None:
        self._session.add(item)
        await self._session.flush()

    async def delete_item(self, item: AgendaItem) -> None:
        await self._session.delete(item)

    async def get_track(self, event_id: UUID, track_id: UUID) -> Track | None:
        statement = select(Track).where(Track.id == track_id, Track.event_id == event_id)
        return await self._session.scalar(statement)

    async def get_speaker(self, speaker_id: UUID) -> Speaker | None:
        return await self._session.get(Speaker, speaker_id)

    async def get_or_create_speaker(self, name: str, email: str) -> Speaker:
        statement = (
            insert(Speaker)
            .values(name=name, email=email)
            .on_conflict_do_nothing(index_elements=[Speaker.email])
        )
        await self._session.execute(statement)
        speaker = await self._session.scalar(select(Speaker).where(Speaker.email == email))
        if speaker is None:
            raise RuntimeError("Speaker profile was not persisted")
        return speaker

    async def list_speakers(
        self,
        *,
        limit: int,
        offset: int,
    ) -> tuple[Sequence[Speaker], int]:
        total = await self._session.scalar(select(func.count()).select_from(Speaker))
        speakers = (
            await self._session.scalars(
                select(Speaker)
                .order_by(Speaker.name.asc(), Speaker.id.asc())
                .limit(limit)
                .offset(offset)
            )
        ).all()
        return speakers, total or 0

    async def add_speaker(self, speaker: Speaker) -> None:
        self._session.add(speaker)
        await self._session.flush()

    async def delete_speaker(self, speaker: Speaker) -> None:
        await self._session.delete(speaker)

    async def get_session(self, session_id: UUID) -> Session | None:
        statement = (
            select(Session)
            .options(
                joinedload(Session.agenda_item),
                selectinload(Session.room),
                selectinload(Session.track),
                selectinload(Session.speaker_links).selectinload(SessionSpeaker.speaker),
            )
            .where(Session.agenda_item_id == session_id)
            .execution_options(populate_existing=True)
        )
        return await self._session.scalar(statement)

    async def get_session_speaker(
        self,
        session_id: UUID,
        speaker_id: UUID,
    ) -> SessionSpeaker | None:
        statement = select(SessionSpeaker).where(
            SessionSpeaker.session_id == session_id,
            SessionSpeaker.speaker_id == speaker_id,
        )
        return await self._session.scalar(statement)

    async def add_session_speaker(self, link: SessionSpeaker) -> None:
        self._session.add(link)

    async def delete_session_speaker(self, link: SessionSpeaker) -> None:
        await self._session.delete(link)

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
