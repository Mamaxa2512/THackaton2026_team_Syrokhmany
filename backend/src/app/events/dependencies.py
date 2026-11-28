"""Service providers for the `events` domain."""

from typing import Annotated

from fastapi import Depends

from app.core.dependencies import SessionDep
from app.events.service import EventService, VenueService


def get_event_service(session: SessionDep) -> EventService:
    return EventService(session)


def get_venue_service(session: SessionDep) -> VenueService:
    return VenueService(session)


EventServiceDep = Annotated[EventService, Depends(get_event_service)]
VenueServiceDep = Annotated[VenueService, Depends(get_venue_service)]
