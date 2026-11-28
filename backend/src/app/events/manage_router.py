"""HTTP endpoints for organizer-owned event management."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, Response

from app.auth.dependencies import CurrentUserDep
from app.core.dependencies import ClockDep
from app.events.dependencies import EventServiceDep
from app.events.schemas import EventCreate, EventList, EventSummary, EventUpdate

router = APIRouter(tags=["events"])
Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0)]


@router.post("/organizers/{organizer_id}/events", status_code=201)
async def create_event(
    organizer_id: UUID,
    payload: EventCreate,
    response: Response,
    event_service: EventServiceDep,
    user: CurrentUserDep,
) -> EventSummary:
    result = await event_service.create_event(organizer_id, payload, user)
    response.headers["Location"] = f"/api/v1/organizers/{organizer_id}/events/{result.id}"
    return result


@router.get("/organizers/{organizer_id}/events/{event_id}")
async def get_team_event(
    organizer_id: UUID,
    event_id: UUID,
    event_service: EventServiceDep,
    user: CurrentUserDep,
) -> EventSummary:
    return await event_service.get_team_event(organizer_id, event_id, user)


@router.patch("/events/{event_id}")
async def update_event(
    event_id: UUID,
    payload: EventUpdate,
    event_service: EventServiceDep,
    user: CurrentUserDep,
    clock: ClockDep,
) -> EventSummary:
    return await event_service.update_event(event_id, payload, user, clock.now())


@router.delete("/events/{event_id}", status_code=204)
async def delete_event(
    event_id: UUID,
    event_service: EventServiceDep,
    user: CurrentUserDep,
) -> None:
    await event_service.delete_event(event_id, user)


@router.get("/users/me/events")
async def my_events(
    event_service: EventServiceDep,
    user: CurrentUserDep,
    organizer_id: Annotated[UUID | None, Query(alias="organizerId")] = None,
    limit: Limit = 20,
    offset: Offset = 0,
) -> EventList:
    return await event_service.list_my_events(
        user, organizer_id=organizer_id, limit=limit, offset=offset
    )
