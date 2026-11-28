"""Use cases for the public event catalog."""

from datetime import date

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import NotFound
from app.events import repository
from app.events.enums import EventType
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
