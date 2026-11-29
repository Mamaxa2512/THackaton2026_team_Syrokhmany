"""Queries for the event catalog, venues and organizer-owned events."""

from collections.abc import Sequence
from datetime import date, datetime
from uuid import UUID

from sqlalchemy import ColumnElement, Select, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.events.enums import EventStatus, EventType, EventVisibility
from app.events.models import Event, EventPerk, Room, Venue


class EventRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    @staticmethod
    def _public_catalog_conditions(
        event_type: EventType | None,
        event_date: date | None,
    ) -> list[ColumnElement[bool]]:
        conditions: list[ColumnElement[bool]] = [
            Event.status == EventStatus.PUBLISHED,
            Event.visibility == EventVisibility.PUBLIC,
        ]
        if event_type is not None:
            conditions.append(Event.type == event_type)
        if event_date is not None:
            conditions.append(
                func.date(func.timezone(Event.timezone, Event.start_at)) == event_date,
            )
        return conditions

    @staticmethod
    def _catalog_statement(conditions: list[ColumnElement[bool]]) -> Select[Event]:
        return (
            select(Event)
            .options(selectinload(Event.organizer), selectinload(Event.venue))
            .where(*conditions)
            .order_by(Event.start_at.asc(), Event.id.asc())
        )

    async def list_public_events(
        self,
        *,
        event_type: EventType | None,
        event_date: date | None,
        limit: int,
        offset: int,
    ) -> tuple[Sequence[Event], int]:
        conditions = self._public_catalog_conditions(event_type, event_date)
        total = await self._session.scalar(
            select(func.count()).select_from(Event).where(*conditions)
        )
        events = (
            await self._session.scalars(
                self._catalog_statement(conditions).limit(limit).offset(offset)
            )
        ).all()
        return events, total or 0

    async def get_event_by_id(self, event_id: UUID) -> Event | None:
        statement = (
            select(Event)
            .options(selectinload(Event.organizer), selectinload(Event.venue))
            .where(Event.id == event_id)
        )
        return await self._session.scalar(statement)

    async def list_events_by_ids(self, event_ids: Sequence[UUID]) -> Sequence[Event]:
        if not event_ids:
            return []
        statement = (
            select(Event)
            .options(selectinload(Event.organizer), selectinload(Event.venue))
            .where(Event.id.in_(event_ids))
        )
        return (await self._session.scalars(statement)).all()

    async def list_events_overlapping(
        self,
        *,
        start_at: datetime,
        end_at: datetime,
    ) -> Sequence[Event]:
        statement = (
            select(Event)
            .options(selectinload(Event.organizer), selectinload(Event.venue))
            .where(
                Event.status == EventStatus.PUBLISHED,
                Event.start_at < end_at,
                Event.end_at > start_at,
            )
            .order_by(Event.start_at.asc(), Event.id.asc())
        )
        return (await self._session.scalars(statement)).all()

    async def get_public_event_by_slug(self, slug: str) -> Event | None:
        statement = (
            select(Event)
            .options(selectinload(Event.organizer), selectinload(Event.venue))
            .where(
                Event.slug == slug,
                Event.status == EventStatus.PUBLISHED,
                Event.visibility.in_([EventVisibility.PUBLIC, EventVisibility.UNLISTED]),
            )
        )
        return await self._session.scalar(statement)

    async def get_public_event_by_id(self, event_id: UUID) -> Event | None:
        statement = (
            select(Event)
            .options(selectinload(Event.organizer), selectinload(Event.venue))
            .where(
                Event.id == event_id,
                Event.status == EventStatus.PUBLISHED,
                Event.visibility == EventVisibility.PUBLIC,
            )
        )
        return await self._session.scalar(statement)

    async def list_active_perks(self, event_id: UUID) -> Sequence[EventPerk]:
        statement = (
            select(EventPerk)
            .where(EventPerk.event_id == event_id, EventPerk.is_active.is_(True))
            .order_by(
                EventPerk.position.asc(),
                EventPerk.created_at.asc(),
                EventPerk.id.asc(),
            )
        )
        return (await self._session.scalars(statement)).all()

    async def slug_exists(self, slug: str) -> bool:
        found = await self._session.scalar(select(Event.id).where(Event.slug == slug).limit(1))
        return found is not None

    async def add_event(self, event: Event) -> None:
        self._session.add(event)
        await self._session.flush()

    async def get_event(
        self,
        event_id: UUID,
        *,
        lock: bool = False,
    ) -> Event | None:
        statement = (
            select(Event)
            .options(selectinload(Event.organizer), selectinload(Event.venue))
            .where(Event.id == event_id)
            .execution_options(populate_existing=True)
        )
        if lock:
            statement = statement.with_for_update()
        return await self._session.scalar(statement)

    async def get_room(self, room_id: UUID) -> Room | None:
        return await self._session.get(Room, room_id)

    async def get_team_event(
        self,
        organizer_id: UUID,
        event_id: UUID,
    ) -> Event | None:
        statement = (
            select(Event)
            .options(selectinload(Event.organizer), selectinload(Event.venue))
            .where(Event.id == event_id, Event.organizer_id == organizer_id)
            .execution_options(populate_existing=True)
        )
        return await self._session.scalar(statement)

    async def list_events_for_organizers(
        self,
        organizer_ids: Sequence[UUID],
        *,
        limit: int,
        offset: int,
    ) -> tuple[Sequence[Event], int]:
        conditions: list[ColumnElement[bool]] = [Event.organizer_id.in_(organizer_ids)]
        total = await self._session.scalar(
            select(func.count()).select_from(Event).where(*conditions)
        )
        events = (
            await self._session.scalars(
                select(Event)
                .options(selectinload(Event.organizer), selectinload(Event.venue))
                .where(*conditions)
                .order_by(Event.start_at.desc(), Event.id.desc())
                .limit(limit)
                .offset(offset)
            )
        ).all()
        return events, total or 0

    async def delete_event(self, event: Event) -> None:
        await self._session.delete(event)


class EventPerkRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list_perks(
        self,
        event_id: UUID,
        *,
        limit: int,
        offset: int,
    ) -> tuple[Sequence[EventPerk], int]:
        total = await self._session.scalar(
            select(func.count()).select_from(EventPerk).where(EventPerk.event_id == event_id)
        )
        perks = (
            await self._session.scalars(
                select(EventPerk)
                .where(EventPerk.event_id == event_id)
                .order_by(
                    EventPerk.position.asc(),
                    EventPerk.created_at.asc(),
                    EventPerk.id.asc(),
                )
                .limit(limit)
                .offset(offset)
            )
        ).all()
        return perks, total or 0

    async def get_perk(self, event_id: UUID, perk_id: UUID) -> EventPerk | None:
        statement = select(EventPerk).where(
            EventPerk.id == perk_id,
            EventPerk.event_id == event_id,
        )
        return await self._session.scalar(statement)

    async def add_perk(self, perk: EventPerk) -> None:
        self._session.add(perk)
        await self._session.flush()

    async def delete_perk(self, perk: EventPerk) -> None:
        await self._session.delete(perk)


class VenueRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list_venues(
        self,
        *,
        limit: int,
        offset: int,
    ) -> tuple[Sequence[Venue], int]:
        total = await self._session.scalar(select(func.count()).select_from(Venue))
        venues = (
            await self._session.scalars(
                select(Venue).order_by(Venue.name.asc(), Venue.id.asc()).limit(limit).offset(offset)
            )
        ).all()
        return venues, total or 0

    async def get_venue(self, venue_id: UUID) -> Venue | None:
        return await self._session.get(Venue, venue_id)

    async def add_venue(self, venue: Venue) -> None:
        self._session.add(venue)
        await self._session.flush()

    async def add_room(self, room: Room) -> None:
        self._session.add(room)
        await self._session.flush()
