"""Reusable team-level role checks for organizer-owned resources."""

from collections.abc import Callable, Coroutine
from typing import Any
from uuid import UUID

from app.auth.dependencies import CurrentUserDep
from app.core.dependencies import SessionDep
from app.organizers import service
from app.organizers.enums import OrganizerRole
from app.organizers.schemas import MemberRead


def require_org_role(
    *roles: OrganizerRole,
) -> Callable[..., Coroutine[Any, Any, MemberRead]]:
    async def dependency(
        organizer_id: UUID,
        session: SessionDep,
        user: CurrentUserDep,
    ) -> MemberRead:
        return await service.require_role(session, organizer_id, user, frozenset(roles))

    return dependency
