"""Queries for the public event catalog."""

from collections.abc import Sequence
from datetime import date, datetime
from uuid import UUID

from sqlalchemy import ColumnElement, Select, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.events.enums import EventStatus, EventType, EventVisibility
from app.events.models import Event, EventPerk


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


def _catalog_statement(conditions: list[ColumnElement[bool]]) -> Select[Event]:
    return (
        select(Event)
        .options(selectinload(Event.venue))
        .where(*conditions)
        .order_by(Event.start_at.asc(), Event.id.asc())
    )


async def list_public_events(
    session: AsyncSession,
    *,
    event_type: EventType | None,
    event_date: date | None,
    limit: int,
    offset: int,
) -> tuple[Sequence[Event], int]:
    conditions = _public_catalog_conditions(event_type, event_date)
    total = await session.scalar(select(func.count()).select_from(Event).where(*conditions))
    events = (
        await session.scalars(_catalog_statement(conditions).limit(limit).offset(offset))
    ).all()
    return events, total or 0


async def get_event_by_id(session: AsyncSession, event_id: UUID) -> Event | None:
    statement = select(Event).options(selectinload(Event.venue)).where(Event.id == event_id)
    return await session.scalar(statement)


async def list_events_overlapping(
    session: AsyncSession,
    *,
    start_at: datetime,
    end_at: datetime,
) -> Sequence[Event]:
    statement = (
        select(Event)
        .options(selectinload(Event.venue))
        .where(
            Event.status == EventStatus.PUBLISHED,
            Event.start_at < end_at,
            Event.end_at > start_at,
        )
        .order_by(Event.start_at.asc(), Event.id.asc())
    )
    return (await session.scalars(statement)).all()


async def get_public_event_by_slug(session: AsyncSession, slug: str) -> Event | None:
    statement = (
        select(Event)
        .options(selectinload(Event.venue))
        .where(
            Event.slug == slug,
            Event.status == EventStatus.PUBLISHED,
            Event.visibility.in_([EventVisibility.PUBLIC, EventVisibility.UNLISTED]),
        )
    )
    return await session.scalar(statement)


async def list_active_perks(session: AsyncSession, event_id: UUID) -> Sequence[EventPerk]:
    statement = (
        select(EventPerk)
        .where(EventPerk.event_id == event_id, EventPerk.is_active.is_(True))
        .order_by(EventPerk.position.asc(), EventPerk.created_at.asc(), EventPerk.id.asc())
    )
    return (await session.scalars(statement)).all()
