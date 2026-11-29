"""HTTP endpoints for public event updates and organizer broadcasts."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query

from app.auth.dependencies import CurrentUserDep
from app.core.dependencies import ClockDep
from app.notifications.dependencies import EventUpdateServiceDep
from app.notifications.schemas import (
    EventBroadcastAccepted,
    EventBroadcastWrite,
    EventUpdateList,
    EventUpdatePreferencesRead,
    EventUpdatePreferencesUpdate,
)

router = APIRouter()
Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0)]


@router.get(
    "/{event_id}/notifications",
    response_model=EventUpdateList,
    summary="List public updates for a published event",
)
async def list_event_updates(
    event_id: UUID,
    service: EventUpdateServiceDep,
    limit: Limit = 50,
    offset: Offset = 0,
) -> EventUpdateList:
    return await service.list_updates(event_id, limit=limit, offset=offset)


@router.post(
    "/{event_id}/notifications",
    response_model=EventBroadcastAccepted,
    status_code=202,
    summary="Queue an organizer announcement",
)
async def create_event_broadcast(
    event_id: UUID,
    payload: EventBroadcastWrite,
    service: EventUpdateServiceDep,
    user: CurrentUserDep,
    clock: ClockDep,
) -> EventBroadcastAccepted:
    result = await service.create_broadcast(
        event_id,
        user,
        payload,
        now=clock.now(),
    )
    return result


@router.get(
    "/{event_id}/notification-preferences",
    response_model=EventUpdatePreferencesRead,
    summary="Get the current user's event notification preferences",
)
async def get_event_notification_preferences(
    event_id: UUID,
    service: EventUpdateServiceDep,
    user: CurrentUserDep,
) -> EventUpdatePreferencesRead:
    return await service.get_preferences(event_id, user)


@router.patch(
    "/{event_id}/notification-preferences",
    response_model=EventUpdatePreferencesRead,
    summary="Update the current user's event notification preferences",
)
async def update_event_notification_preferences(
    event_id: UUID,
    payload: EventUpdatePreferencesUpdate,
    service: EventUpdateServiceDep,
    user: CurrentUserDep,
) -> EventUpdatePreferencesRead:
    return await service.update_preferences(event_id, user, payload)
