"""HTTP endpoints for the staff roster and on-site staff check-in."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, Response

from app.auth.dependencies import CurrentUserDep
from app.core.dependencies import ClockDep
from app.events.dependencies import EventAccessDep, EventLeadAccessDep
from app.organizers.dependencies import OrganizerServiceDep
from app.organizers.schemas import (
    EventStaffCreate,
    EventStaffList,
    EventStaffMemberRead,
    EventStaffUpdate,
)

router = APIRouter(tags=["staff"])
Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0)]


@router.get(
    "/events/{event_id}/staff",
    response_model=EventStaffList,
    summary="List the staff of an event with on-site status",
)
async def list_event_staff(
    event_id: UUID,
    access: EventAccessDep,
    organizer_service: OrganizerServiceDep,
    limit: Limit = 20,
    offset: Offset = 0,
) -> EventStaffList:
    """Return a page of the event staff and how many are checked in."""
    return await organizer_service.list_event_staff(event_id, limit, offset)


@router.put(
    "/events/{event_id}/staff/me/check-in",
    response_model=EventStaffMemberRead,
    summary="Check the current user in on site",
)
async def self_check_in(
    event_id: UUID,
    access: EventAccessDep,
    user: CurrentUserDep,
    organizer_service: OrganizerServiceDep,
    clock: ClockDep,
) -> EventStaffMemberRead:
    """Create the staff row if the user is an organizer member, then check in."""
    return await organizer_service.self_check_in(
        event_id,
        access.organizer.id,
        user,
        clock.now(),
    )


@router.delete(
    "/events/{event_id}/staff/me/check-in",
    status_code=204,
    summary="Check the current user out on site",
)
async def self_check_out(
    event_id: UUID,
    access: EventAccessDep,
    user: CurrentUserDep,
    organizer_service: OrganizerServiceDep,
) -> None:
    """Clear the current user's arrival time; repeated calls are harmless."""
    await organizer_service.self_check_out(event_id, user.id)


@router.post(
    "/events/{event_id}/staff",
    status_code=201,
    response_model=EventStaffMemberRead,
    summary="Assign a single-event staff member by email",
)
async def assign_event_staff(
    event_id: UUID,
    payload: EventStaffCreate,
    response: Response,
    access: EventLeadAccessDep,
    organizer_service: OrganizerServiceDep,
    clock: ClockDep,
) -> EventStaffMemberRead:
    result = await organizer_service.assign_event_staff(event_id, payload, clock.now())
    response.headers["Location"] = f"/api/v1/events/{event_id}/staff/{result.user_id}"
    return result


@router.delete(
    "/events/{event_id}/staff/{user_id}",
    status_code=204,
    summary="Remove a single-event staff member",
)
async def remove_event_staff(
    event_id: UUID,
    user_id: UUID,
    access: EventLeadAccessDep,
    organizer_service: OrganizerServiceDep,
) -> None:
    """Delete the assignment; repeated calls are harmless."""
    await organizer_service.remove_event_staff(event_id, user_id)


@router.patch(
    "/events/{event_id}/staff/{user_id}",
    response_model=EventStaffMemberRead,
    summary="Update a staff member's check-in or role label",
)
async def update_event_staff(
    event_id: UUID,
    user_id: UUID,
    payload: EventStaffUpdate,
    access: EventLeadAccessDep,
    organizer_service: OrganizerServiceDep,
    clock: ClockDep,
) -> EventStaffMemberRead:
    return await organizer_service.update_event_staff(
        event_id,
        user_id,
        payload,
        clock.now(),
    )
