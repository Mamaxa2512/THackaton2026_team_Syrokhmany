"""Service providers and team-level role checks for the `organizers` domain."""

from collections.abc import Callable, Coroutine
from typing import Annotated, Any
from uuid import UUID

from fastapi import Depends

from app.auth.dependencies import CurrentUserDep
from app.core.dependencies import SessionDep
from app.organizers.enums import EventRole, OrganizerRole
from app.organizers.schemas import EventStaffRead, MemberRead
from app.organizers.service import OrganizerService


def get_organizer_service(session: SessionDep) -> OrganizerService:
    return OrganizerService(session)


OrganizerServiceDep = Annotated[OrganizerService, Depends(get_organizer_service)]


def require_org_role(
    *roles: OrganizerRole,
) -> Callable[..., Coroutine[Any, Any, MemberRead]]:
    async def dependency(
        organizer_id: UUID,
        organizer_service: OrganizerServiceDep,
        user: CurrentUserDep,
    ) -> MemberRead:
        return await organizer_service.require_role(organizer_id, user, frozenset(roles))

    return dependency


def require_event_role(
    *roles: EventRole,
) -> Callable[..., Coroutine[Any, Any, EventStaffRead]]:
    async def dependency(
        event_id: UUID,
        organizer_service: OrganizerServiceDep,
        user: CurrentUserDep,
    ) -> EventStaffRead:
        return await organizer_service.require_event_role(event_id, user, frozenset(roles))

    return dependency


EventStaffDep = Annotated[
    EventStaffRead,
    Depends(require_event_role(EventRole.LEAD, EventRole.STAFF)),
]
EventLeadDep = Annotated[EventStaffRead, Depends(require_event_role(EventRole.LEAD))]
