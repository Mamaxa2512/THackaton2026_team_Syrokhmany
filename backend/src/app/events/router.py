"""Public HTTP endpoints of the event catalog."""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Query, Response

from app.core.dependencies import SettingsDep
from app.events.calendar import build_event_calendar
from app.events.dependencies import EventServiceDep
from app.events.enums import EventType
from app.events.schemas import EventList

router = APIRouter()


@router.get("", response_model=EventList, summary="List public events")
async def list_events(
    event_service: EventServiceDep,
    event_type: Annotated[EventType | None, Query(alias="type")] = None,
    event_date: Annotated[date | None, Query(alias="date")] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> EventList:
    """Return published and public events ordered by start time.

    `date` keeps events whose local start date (in the event timezone) matches.
    """
    return await event_service.list_public_events(
        event_type=event_type,
        event_date=event_date,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/{slug}/calendar.ics",
    summary="Download an event as an .ics calendar",
    response_class=Response,
)
async def download_event_calendar(
    slug: str,
    event_service: EventServiceDep,
    settings: SettingsDep,
) -> Response:
    """Return the public event as a calendar file."""
    event = await event_service.get_public_event(slug)
    content = build_event_calendar(event, app_url=settings.app_url)
    return Response(
        content=content,
        media_type="text/calendar; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="event-{event.slug}.ics"',
        },
    )
