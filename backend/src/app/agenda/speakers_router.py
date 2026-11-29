"""HTTP endpoints for the global speaker reference catalog."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, Response

from app.agenda.dependencies import AgendaServiceDep
from app.agenda.schemas import SpeakerCreate, SpeakerList, SpeakerRead, SpeakerUpdate
from app.auth.dependencies import CurrentUserDep

router = APIRouter(tags=["speakers"])
Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0)]


@router.get("/speakers")
async def list_speakers(
    agenda_service: AgendaServiceDep,
    user: CurrentUserDep,
    limit: Limit = 20,
    offset: Offset = 0,
) -> SpeakerList:
    return await agenda_service.list_speakers(limit=limit, offset=offset, user=user)


@router.post("/speakers", status_code=201)
async def create_speaker(
    payload: SpeakerCreate,
    response: Response,
    agenda_service: AgendaServiceDep,
    user: CurrentUserDep,
) -> SpeakerRead:
    result = await agenda_service.create_speaker(payload, user)
    response.headers["Location"] = f"/api/v1/speakers/{result.id}"
    return result


@router.get("/speakers/{speaker_id}")
async def get_speaker(
    speaker_id: UUID,
    agenda_service: AgendaServiceDep,
    user: CurrentUserDep,
) -> SpeakerRead:
    return await agenda_service.get_speaker(speaker_id, user)


@router.patch("/speakers/{speaker_id}")
async def update_speaker(
    speaker_id: UUID,
    payload: SpeakerUpdate,
    agenda_service: AgendaServiceDep,
    user: CurrentUserDep,
) -> SpeakerRead:
    return await agenda_service.update_speaker(speaker_id, payload, user)


@router.delete("/speakers/{speaker_id}", status_code=204)
async def delete_speaker(
    speaker_id: UUID,
    agenda_service: AgendaServiceDep,
    user: CurrentUserDep,
) -> None:
    await agenda_service.delete_speaker(speaker_id, user)
