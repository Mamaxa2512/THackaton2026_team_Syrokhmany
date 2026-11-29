"""HTTP endpoints for managing the agenda of an event."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, Response

from app.agenda.dependencies import AgendaServiceDep
from app.agenda.schemas import (
    AgendaItemCreate,
    AgendaItemList,
    AgendaItemRead,
    AgendaItemUpdate,
    SessionUpdate,
    SpeakerAssignment,
    SpeakerAssignmentWrite,
    SpeakerCreate,
    SpeakerRead,
    TrackCreate,
    TrackRead,
)
from app.auth.dependencies import CurrentUserDep

router = APIRouter(tags=["agenda"])
Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0)]


@router.get(
    "/events/{event_id}/agenda-items",
    response_model=AgendaItemList,
    summary="List the agenda of an event",
)
async def list_agenda_items(
    event_id: UUID,
    agenda_service: AgendaServiceDep,
    user: CurrentUserDep,
    limit: Limit = 20,
    offset: Offset = 0,
) -> AgendaItemList:
    """Return a page of the event's agenda, including draft sessions."""
    return await agenda_service.list_agenda_items(
        event_id,
        user,
        limit=limit,
        offset=offset,
    )


@router.post(
    "/events/{event_id}/agenda-items",
    status_code=201,
    summary="Add an item to the agenda of an event",
)
async def create_agenda_item(
    event_id: UUID,
    payload: AgendaItemCreate,
    response: Response,
    agenda_service: AgendaServiceDep,
    user: CurrentUserDep,
) -> AgendaItemRead:
    result = await agenda_service.create_agenda_item(event_id, payload, user)
    response.headers["Location"] = f"/api/v1/events/{event_id}/agenda-items/{result.id}"
    return result


@router.get(
    "/events/{event_id}/agenda-items/{item_id}",
    summary="Get one agenda item of an event",
)
async def get_agenda_item(
    event_id: UUID,
    item_id: UUID,
    agenda_service: AgendaServiceDep,
    user: CurrentUserDep,
) -> AgendaItemRead:
    return await agenda_service.get_agenda_item(event_id, item_id, user)


@router.patch(
    "/events/{event_id}/agenda-items/{item_id}",
    summary="Update one agenda item of an event",
)
async def update_agenda_item(
    event_id: UUID,
    item_id: UUID,
    payload: AgendaItemUpdate,
    agenda_service: AgendaServiceDep,
    user: CurrentUserDep,
) -> AgendaItemRead:
    return await agenda_service.update_agenda_item(event_id, item_id, payload, user)


@router.delete(
    "/events/{event_id}/agenda-items/{item_id}",
    status_code=204,
    summary="Delete one agenda item of an event",
)
async def delete_agenda_item(
    event_id: UUID,
    item_id: UUID,
    agenda_service: AgendaServiceDep,
    user: CurrentUserDep,
) -> None:
    await agenda_service.delete_agenda_item(event_id, item_id, user)


@router.post(
    "/events/{event_id}/tracks",
    status_code=201,
    summary="Create a track of an event",
)
async def create_track(
    event_id: UUID,
    payload: TrackCreate,
    response: Response,
    agenda_service: AgendaServiceDep,
    user: CurrentUserDep,
) -> TrackRead:
    result = await agenda_service.create_track(event_id, payload, user)
    response.headers["Location"] = f"/api/v1/events/{event_id}/tracks/{result.id}"
    return result


@router.post(
    "/speakers",
    status_code=201,
    summary="Create a speaker",
)
async def create_speaker(
    payload: SpeakerCreate,
    response: Response,
    agenda_service: AgendaServiceDep,
    user: CurrentUserDep,
) -> SpeakerRead:
    result = await agenda_service.create_speaker(payload, user)
    response.headers["Location"] = f"/api/v1/speakers/{result.id}"
    return result


@router.patch(
    "/sessions/{session_id}",
    summary="Update the details of a session",
)
async def update_session(
    session_id: UUID,
    payload: SessionUpdate,
    agenda_service: AgendaServiceDep,
    user: CurrentUserDep,
) -> AgendaItemRead:
    return await agenda_service.update_session(session_id, payload, user)


@router.get(
    "/sessions/{session_id}/speakers",
    summary="List the speakers of a session",
)
async def list_session_speakers(
    session_id: UUID,
    agenda_service: AgendaServiceDep,
    user: CurrentUserDep,
) -> list[SpeakerAssignment]:
    return await agenda_service.list_session_speakers(session_id, user)


@router.put(
    "/sessions/{session_id}/speakers/{speaker_id}",
    summary="Attach a speaker to a session or replace their role",
    responses={
        200: {"description": "Speaker role replaced"},
        201: {
            "description": "Speaker attached",
            "headers": {
                "Location": {
                    "description": "URL of the session speaker resource",
                    "schema": {"type": "string"},
                },
            },
        },
    },
)
async def attach_speaker(
    session_id: UUID,
    speaker_id: UUID,
    payload: SpeakerAssignmentWrite,
    response: Response,
    agenda_service: AgendaServiceDep,
    user: CurrentUserDep,
) -> SpeakerAssignment:
    assignment, created = await agenda_service.attach_speaker(
        session_id,
        speaker_id,
        payload.role,
        user,
    )
    if created:
        response.status_code = 201
        response.headers["Location"] = f"/api/v1/sessions/{session_id}/speakers/{speaker_id}"
    return assignment


@router.delete(
    "/sessions/{session_id}/speakers/{speaker_id}",
    status_code=204,
    summary="Detach a speaker from a session",
)
async def detach_speaker(
    session_id: UUID,
    speaker_id: UUID,
    agenda_service: AgendaServiceDep,
    user: CurrentUserDep,
) -> None:
    await agenda_service.detach_speaker(session_id, speaker_id, user)
