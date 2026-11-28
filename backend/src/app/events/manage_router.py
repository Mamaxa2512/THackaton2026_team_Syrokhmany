"""HTTP endpoints for organizer-owned event management."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, Response

from app.auth.dependencies import CurrentUserDep
from app.core.dependencies import ClockDep
from app.events.dependencies import EventServiceDep
from app.events.schemas import EventCreate, EventList, EventSummary, EventUpdate
from app.organizers.schemas import (
    EventStaffCreate,
    EventStaffList,
    EventStaffMemberRead,
    EventStaffUpdate,
)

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


@router.get("/events/{event_id}/staff", response_model=EventStaffList)
async def list_event_staff(
    event_id: UUID,
    event_service: EventServiceDep,
    user: CurrentUserDep,
    limit: Limit = 20,
    offset: Offset = 0,
) -> EventStaffList:
    return await event_service.list_event_staff(
        event_id,
        user,
        limit=limit,
        offset=offset,
    )


@router.post(
    "/events/{event_id}/staff",
    status_code=201,
    response_model=EventStaffMemberRead,
)
async def add_event_staff(
    event_id: UUID,
    payload: EventStaffCreate,
    response: Response,
    event_service: EventServiceDep,
    user: CurrentUserDep,
    clock: ClockDep,
) -> EventStaffMemberRead:
    staff = await event_service.add_event_staff(event_id, payload, user, clock.now())
    response.headers["Location"] = f"/api/v1/events/{event_id}/staff/{staff.user_id}"
    return staff


@router.delete("/events/{event_id}/staff/{user_id}", status_code=204)
async def remove_event_staff(
    event_id: UUID,
    user_id: UUID,
    event_service: EventServiceDep,
    user: CurrentUserDep,
) -> None:
    await event_service.remove_event_staff(event_id, user_id, user)


@router.patch(
    "/events/{event_id}/staff/{user_id}",
    response_model=EventStaffMemberRead,
)
async def update_event_staff(
    event_id: UUID,
    user_id: UUID,
    payload: EventStaffUpdate,
    event_service: EventServiceDep,
    user: CurrentUserDep,
    clock: ClockDep,
) -> EventStaffMemberRead:
    return await event_service.update_event_staff(
        event_id,
        user_id,
        payload,
        user,
        clock.now(),
    )


@router.put(
    "/events/{event_id}/staff/me/check-in",
    response_model=EventStaffMemberRead,
    summary="Mark the current staff member on-site",
)
async def check_in_myself_as_event_staff(
    event_id: UUID,
    event_service: EventServiceDep,
    user: CurrentUserDep,
    clock: ClockDep,
) -> EventStaffMemberRead:
    staff = await event_service.set_my_event_staff_presence(
        event_id,
        user,
        checked_in=True,
        now=clock.now(),
    )
    if staff is None:  # pragma: no cover - check-in always creates a record
        raise RuntimeError("Staff check-in did not create a staff record")
    return staff


@router.delete(
    "/events/{event_id}/staff/me/check-in",
    status_code=204,
    summary="Mark the current staff member off-site",
)
async def check_out_myself_as_event_staff(
    event_id: UUID,
    event_service: EventServiceDep,
    user: CurrentUserDep,
    clock: ClockDep,
) -> None:
    await event_service.set_my_event_staff_presence(
        event_id,
        user,
        checked_in=False,
        now=clock.now(),
    )
