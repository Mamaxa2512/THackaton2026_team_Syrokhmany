"""HTTP endpoints for the on-site perks of one event."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, Response

from app.auth.dependencies import CurrentUserDep
from app.events.dependencies import EventPerkServiceDep
from app.events.schemas import EventPerkCreate, EventPerkList, EventPerkRead, EventPerkUpdate

router = APIRouter(tags=["perks"])
Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0)]


@router.get(
    "/events/{event_id}/perks",
    response_model=EventPerkList,
    summary="List the perks of an event",
)
async def list_perks(
    event_id: UUID,
    perk_service: EventPerkServiceDep,
    user: CurrentUserDep,
    limit: Limit = 20,
    offset: Offset = 0,
) -> EventPerkList:
    """Return a page of the event's perks, including inactive ones."""
    return await perk_service.list_perks(event_id, user, limit=limit, offset=offset)


@router.post(
    "/events/{event_id}/perks",
    status_code=201,
    summary="Add a perk to an event",
)
async def create_perk(
    event_id: UUID,
    payload: EventPerkCreate,
    response: Response,
    perk_service: EventPerkServiceDep,
    user: CurrentUserDep,
) -> EventPerkRead:
    result = await perk_service.create_perk(event_id, payload, user)
    response.headers["Location"] = f"/api/v1/events/{event_id}/perks/{result.id}"
    return result


@router.get(
    "/events/{event_id}/perks/{perk_id}",
    summary="Get one perk of an event",
)
async def get_perk(
    event_id: UUID,
    perk_id: UUID,
    perk_service: EventPerkServiceDep,
    user: CurrentUserDep,
) -> EventPerkRead:
    return await perk_service.get_perk(event_id, perk_id, user)


@router.patch(
    "/events/{event_id}/perks/{perk_id}",
    summary="Update a perk of an event",
)
async def update_perk(
    event_id: UUID,
    perk_id: UUID,
    payload: EventPerkUpdate,
    perk_service: EventPerkServiceDep,
    user: CurrentUserDep,
) -> EventPerkRead:
    return await perk_service.update_perk(event_id, perk_id, payload, user)


@router.delete(
    "/events/{event_id}/perks/{perk_id}",
    status_code=204,
    summary="Delete a perk of an event",
)
async def delete_perk(
    event_id: UUID,
    perk_id: UUID,
    perk_service: EventPerkServiceDep,
    user: CurrentUserDep,
) -> None:
    await perk_service.delete_perk(event_id, perk_id, user)
