"""Public HTTP endpoints of the event catalog."""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import SessionDep, SettingsDep
from app.db.session import get_session
from app.events import service
from app.events.calendar import build_event_calendar
from app.events.enums import EventType
from app.events.schemas import EventList

router = APIRouter()


@router.get("", response_model=EventList, summary="List public events")
async def list_events(
    session: Annotated[AsyncSession, Depends(get_session)],
    event_type: Annotated[EventType | None, Query(alias="type")] = None,
    event_date: Annotated[date | None, Query(alias="date")] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> EventList:
    """Return published and public events ordered by start time.

    `date` keeps events whose local start date (in the event timezone) matches.
    """
    return await service.list_public_events(
        session,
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
    session: SessionDep,
    settings: SettingsDep,
) -> Response:
    """Return the public event as a calendar file."""
    event = await service.get_public_event(session, slug)
    content = build_event_calendar(event, app_url=settings.app_url)
    return Response(
        content=content,
        media_type="text/calendar; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="event-{event.slug}.ics"',
        },
    )
