"""Service providers and event-level access checks for the `events` domain."""

from typing import Annotated
from uuid import UUID

from fastapi import Depends

from app.auth.dependencies import CurrentUserDep
from app.core.dependencies import SessionDep
from app.events.schemas import EventSummary
from app.events.service import EventPerkService, EventService, VenueService


def get_event_service(session: SessionDep) -> EventService:
    return EventService(session)


def get_event_perk_service(session: SessionDep) -> EventPerkService:
    return EventPerkService(session)


def get_venue_service(session: SessionDep) -> VenueService:
    return VenueService(session)


EventServiceDep = Annotated[EventService, Depends(get_event_service)]
EventPerkServiceDep = Annotated[EventPerkService, Depends(get_event_perk_service)]
VenueServiceDep = Annotated[VenueService, Depends(get_venue_service)]


async def require_event_access(
    event_id: UUID,
    event_service: EventServiceDep,
    user: CurrentUserDep,
) -> EventSummary:
    return await event_service.require_event_access(event_id, user)


async def require_event_lead_access(
    event_id: UUID,
    event_service: EventServiceDep,
    user: CurrentUserDep,
) -> EventSummary:
    return await event_service.require_event_access(event_id, user, lead=True)


EventAccessDep = Annotated[EventSummary, Depends(require_event_access)]
EventLeadAccessDep = Annotated[EventSummary, Depends(require_event_lead_access)]
