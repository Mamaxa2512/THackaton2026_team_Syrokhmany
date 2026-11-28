"""Serialize a personal plan as an RFC 5545 calendar."""

from collections.abc import Sequence
from datetime import datetime

from app.agenda.schemas import AgendaItemRead
from app.core.ics import CalendarEvent, build_calendar
from app.events.schemas import EventSummary


def _venue_location(event: EventSummary) -> str:
    if event.venue is None:
        return ""
    if event.venue.address:
        return f"{event.venue.name}, {event.venue.address}"
    return event.venue.name


def build_plan_calendar(
    event: EventSummary,
    items: Sequence[AgendaItemRead],
    *,
    app_url: str,
    now: datetime | None = None,
) -> bytes:
    """Return one VEVENT per selected slot, with UTC timestamps."""
    event_url = f"{app_url.rstrip('/')}/events/{event.slug}"
    venue = _venue_location(event)
    calendar_events: list[CalendarEvent] = []

    for item in items:
        location = item.room.name if item.room is not None else venue
        description_parts = [
            part
            for part in (
                item.description,
                item.track.name if item.track is not None else None,
            )
            if part
        ]
        calendar_events.append(
            CalendarEvent(
                uid=f"agenda-item-{item.id}@event-experience",
                summary=item.title,
                start_at=item.time_slot.start_at,
                end_at=item.time_slot.end_at,
                description="\n".join(description_parts),
                location=location,
                url=item.online_url or event_url,
            )
        )

    return build_calendar(
        calendar_events,
        calendar_name=f"{event.title} — plan",
        now=now,
    )
