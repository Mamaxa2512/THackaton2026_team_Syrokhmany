"""Use cases for the public event catalog."""

from datetime import UTC, date, datetime, time, timedelta
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import NotFound
from app.events import repository
from app.events.enums import EventStatus, EventType
from app.events.models import Event
from app.events.schemas import EventList, EventPerkRead, EventSummary, PublicEvent, VenueRead


def _to_summary(event: Event) -> EventSummary:
    return EventSummary(
        id=event.id,
        slug=event.slug,
        title=event.title,
        description=event.description,
        type=event.type,
        status=event.status,
        visibility=event.visibility,
        start_at=event.start_at,
        end_at=event.end_at,
        timezone=event.timezone,
        default_language=event.default_language,
        registration_required=event.registration_required,
        venue=VenueRead.model_validate(event.venue) if event.venue is not None else None,
    )


async def list_public_events(
    session: AsyncSession,
    *,
    event_type: EventType | None,
    event_date: date | None,
    limit: int,
    offset: int,
) -> EventList:
    events, total = await repository.list_public_events(
        session,
        event_type=event_type,
        event_date=event_date,
        limit=limit,
        offset=offset,
    )
    return EventList(
        items=[_to_summary(event) for event in events],
        total=total,
        limit=limit,
        offset=offset,
    )


async def get_public_event(session: AsyncSession, slug: str) -> PublicEvent:
    event = await repository.get_public_event_by_slug(session, slug)
    if event is None:
        raise NotFound("Event not found")

    perks = await repository.list_active_perks(session, event.id)
    return PublicEvent(
        **_to_summary(event).model_dump(),
        perks=[EventPerkRead.model_validate(perk) for perk in perks],
    )


async def get_event_summary(session: AsyncSession, event_id: UUID) -> EventSummary:
    """Return the catalog view of one event by id."""
    event = await repository.get_event_by_id(session, event_id)
    if event is None:
        raise NotFound("Event not found")
    return _to_summary(event)


async def get_published_event_summary(session: AsyncSession, event_id: UUID) -> EventSummary:
    """Return an event that can accept registrations and notifications."""
    event = await get_event_summary(session, event_id)
    if event.status != EventStatus.PUBLISHED:
        raise NotFound("Event not found")
    return event


async def list_events_for_day(session: AsyncSession, day: date) -> list[EventSummary]:
    """Return published events whose local date range covers `day`.

    The broad UTC window covers every possible timezone offset; the exact
    check is done in the event's own timezone.
    """
    broad_start = datetime.combine(day - timedelta(days=1), time.min, tzinfo=UTC)
    broad_end = datetime.combine(day + timedelta(days=2), time.min, tzinfo=UTC)
    events = await repository.list_events_overlapping(
        session,
        start_at=broad_start,
        end_at=broad_end,
    )

    result: list[EventSummary] = []
    for event in events:
        zone = ZoneInfo(event.timezone)
        local_start = event.start_at.astimezone(zone)
        local_end = (event.end_at - timedelta(microseconds=1)).astimezone(zone)
        if local_start.date() <= day <= local_end.date():
            result.append(_to_summary(event))
    return result
