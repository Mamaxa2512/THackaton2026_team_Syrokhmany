"""HTTP endpoints for event updates: the public feed and organizer broadcasts."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query

from app.auth.dependencies import CurrentUserDep
from app.core.dependencies import (
    ClockDep,
    EmailSenderDep,
    SettingsDep,
    WebPushSenderDep,
)
from app.events.dependencies import EventAccessDep
from app.notifications.dependencies import AnnouncementServiceDep
from app.notifications.schemas import (
    AnnouncementCreate,
    AnnouncementRead,
    EventUpdateList,
)

router = APIRouter(tags=["notifications"])


@router.get(
    "/{event_id}/notifications",
    response_model=EventUpdateList,
    summary="List the updates of a published event",
)
async def list_event_updates(
    event_id: UUID,
    service: AnnouncementServiceDep,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> EventUpdateList:
    """Return the public updates feed of one event, newest first."""
    return await service.list_updates(event_id, limit=limit, offset=offset)


@router.post(
    "/{event_id}/notifications",
    response_model=AnnouncementRead,
    status_code=202,
    summary="Broadcast an update to the attendees of an event",
)
async def broadcast_event_update(
    event_id: UUID,
    payload: AnnouncementCreate,
    _event: EventAccessDep,
    service: AnnouncementServiceDep,
    user: CurrentUserDep,
    clock: ClockDep,
    email_sender: EmailSenderDep,
    push_sender: WebPushSenderDep,
    settings: SettingsDep,
) -> AnnouncementRead:
    """Persist the broadcast and fan it out to the selected audience."""
    return await service.broadcast(
        event_id,
        payload,
        user,
        now=clock.now(),
        email_sender=email_sender,
        push_sender=push_sender,
        settings=settings,
    )
