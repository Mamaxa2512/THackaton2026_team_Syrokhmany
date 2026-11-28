from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, Response

from app.auth.dependencies import CurrentUserDep
from app.core.dependencies import ClockDep, EmailSenderDep, SessionDep, SettingsDep
from app.organizers import service
from app.organizers.schemas import (
    InvitationAccept,
    InvitationCreate,
    InvitationRead,
    MemberRead,
    MemberUpdate,
    OrganizerCreate,
    OrganizerRead,
)

router = APIRouter(tags=["organizers"])
Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0)]


@router.post("/organizers", status_code=201)
async def create_organizer(
    payload: OrganizerCreate,
    response: Response,
    session: SessionDep,
    user: CurrentUserDep,
    clock: ClockDep,
) -> OrganizerRead:
    result = await service.create_organizer(session, payload, user, clock.now())
    response.headers["Location"] = f"/api/v1/organizers/{result.id}"
    return result


@router.get("/users/me/organizers")
async def my_organizers(
    session: SessionDep,
    user: CurrentUserDep,
    limit: Limit = 20,
    offset: Offset = 0,
) -> list[OrganizerRead]:
    return await service.list_organizers(session, user, limit, offset)


@router.get("/organizers/{organizer_id}")
async def get_organizer(
    organizer_id: UUID,
    session: SessionDep,
    user: CurrentUserDep,
) -> OrganizerRead:
    return await service.get_organizer(session, organizer_id, user)


@router.get("/organizers/{organizer_id}/members")
async def members(
    organizer_id: UUID,
    session: SessionDep,
    user: CurrentUserDep,
    limit: Limit = 20,
    offset: Offset = 0,
) -> list[MemberRead]:
    return await service.list_members(session, organizer_id, user, limit, offset)


@router.patch("/organizers/{organizer_id}/members/{user_id}")
async def update_member(
    organizer_id: UUID,
    user_id: UUID,
    payload: MemberUpdate,
    session: SessionDep,
    user: CurrentUserDep,
    clock: ClockDep,
) -> MemberRead:
    return await service.change_member(
        session, organizer_id, user_id, user, payload.role, clock.now()
    )


@router.delete("/organizers/{organizer_id}/members/{user_id}", status_code=204)
async def remove_member(
    organizer_id: UUID,
    user_id: UUID,
    session: SessionDep,
    user: CurrentUserDep,
    clock: ClockDep,
) -> None:
    await service.change_member(session, organizer_id, user_id, user, None, clock.now())


@router.post("/organizers/{organizer_id}/invitations", status_code=201)
async def invite(
    organizer_id: UUID,
    payload: InvitationCreate,
    response: Response,
    session: SessionDep,
    user: CurrentUserDep,
    clock: ClockDep,
    settings: SettingsDep,
    sender: EmailSenderDep,
) -> InvitationRead:
    result = await service.create_invitation(
        session,
        organizer_id,
        payload,
        user,
        clock.now(),
        settings,
        sender,
    )
    response.headers["Location"] = f"/api/v1/invitations/{result.id}"
    return result


@router.get("/organizers/{organizer_id}/invitations")
async def invitations(
    organizer_id: UUID,
    session: SessionDep,
    user: CurrentUserDep,
    limit: Limit = 20,
    offset: Offset = 0,
) -> list[InvitationRead]:
    return await service.list_invitations(session, organizer_id, user, limit, offset)


@router.patch("/invitations/{invitation_id}")
async def accept(
    invitation_id: UUID,
    payload: InvitationAccept,
    session: SessionDep,
    user: CurrentUserDep,
    clock: ClockDep,
) -> InvitationRead:
    return await service.accept_invitation(session, invitation_id, payload.token, user, clock.now())
