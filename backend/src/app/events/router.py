"""Public HTTP endpoints of the event catalog."""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Query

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
