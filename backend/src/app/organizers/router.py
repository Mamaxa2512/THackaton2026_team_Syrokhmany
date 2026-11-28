from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, Response

from app.auth.dependencies import CurrentUserDep
from app.core.dependencies import ClockDep, EmailSenderDep, SettingsDep
from app.organizers.dependencies import OrganizerServiceDep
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
    organizer_service: OrganizerServiceDep,
    user: CurrentUserDep,
    clock: ClockDep,
) -> OrganizerRead:
    result = await organizer_service.create_organizer(payload, user, clock.now())
    response.headers["Location"] = f"/api/v1/organizers/{result.id}"
    return result


@router.get("/users/me/organizers")
async def my_organizers(
    organizer_service: OrganizerServiceDep,
    user: CurrentUserDep,
    limit: Limit = 20,
    offset: Offset = 0,
) -> list[OrganizerRead]:
    return await organizer_service.list_organizers(user, limit, offset)


@router.get("/organizers/{organizer_id}")
async def get_organizer(
    organizer_id: UUID,
    organizer_service: OrganizerServiceDep,
    user: CurrentUserDep,
) -> OrganizerRead:
    return await organizer_service.get_organizer(organizer_id, user)


@router.get("/organizers/{organizer_id}/members")
async def members(
    organizer_id: UUID,
    organizer_service: OrganizerServiceDep,
    user: CurrentUserDep,
    limit: Limit = 20,
    offset: Offset = 0,
) -> list[MemberRead]:
    return await organizer_service.list_members(organizer_id, user, limit, offset)


@router.patch("/organizers/{organizer_id}/members/{user_id}")
async def update_member(
    organizer_id: UUID,
    user_id: UUID,
    payload: MemberUpdate,
    organizer_service: OrganizerServiceDep,
    user: CurrentUserDep,
    clock: ClockDep,
) -> MemberRead:
    return await organizer_service.change_member(
        organizer_id, user_id, user, payload.role, clock.now()
    )


@router.delete("/organizers/{organizer_id}/members/{user_id}", status_code=204)
async def remove_member(
    organizer_id: UUID,
    user_id: UUID,
    organizer_service: OrganizerServiceDep,
    user: CurrentUserDep,
    clock: ClockDep,
) -> None:
    await organizer_service.change_member(organizer_id, user_id, user, None, clock.now())


@router.post("/organizers/{organizer_id}/invitations", status_code=201)
async def invite(
    organizer_id: UUID,
    payload: InvitationCreate,
    response: Response,
    organizer_service: OrganizerServiceDep,
    user: CurrentUserDep,
    clock: ClockDep,
    settings: SettingsDep,
    sender: EmailSenderDep,
) -> InvitationRead:
    result = await organizer_service.create_invitation(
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
    organizer_service: OrganizerServiceDep,
    user: CurrentUserDep,
    limit: Limit = 20,
    offset: Offset = 0,
) -> list[InvitationRead]:
    return await organizer_service.list_invitations(organizer_id, user, limit, offset)


@router.patch("/invitations/{invitation_id}")
async def accept(
    invitation_id: UUID,
    payload: InvitationAccept,
    organizer_service: OrganizerServiceDep,
    user: CurrentUserDep,
    clock: ClockDep,
) -> InvitationRead:
    return await organizer_service.accept_invitation(
        invitation_id, payload.token, user, clock.now()
    )
