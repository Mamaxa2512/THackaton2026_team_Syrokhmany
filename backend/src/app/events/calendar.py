"""Serialize an event as an RFC 5545 calendar."""

from datetime import datetime

from app.core.ics import CalendarEvent, build_calendar
from app.events.schemas import EventSummary


def _location(event: EventSummary) -> str:
    if event.venue is None:
        return ""
    if event.venue.address:
        return f"{event.venue.name}, {event.venue.address}"
    return event.venue.name


def build_event_calendar(
    event: EventSummary,
    *,
    app_url: str,
    now: datetime | None = None,
) -> bytes:
    """Return a one-event VCALENDAR; times are UTC for every viewer."""
    calendar_event = CalendarEvent(
        uid=f"event-{event.id}@event-experience",
        summary=event.title,
        start_at=event.start_at,
        end_at=event.end_at,
        description=event.description,
        location=_location(event),
        url=f"{app_url.rstrip('/')}/events/{event.slug}",
    )
    return build_calendar(
        [calendar_event],
        calendar_name=event.title,
        now=now,
    )
