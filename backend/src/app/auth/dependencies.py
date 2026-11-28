"""Access checks for the current user."""

from typing import Annotated

from fastapi import Depends, Request

from app.auth import service
from app.auth.constants import SESSION_COOKIE_NAME
from app.core.dependencies import ClockDep, SessionDep
from app.core.errors import Unauthorized
from app.users.schemas import UserRead


async def get_current_user(
    request: Request,
    session: SessionDep,
    clock: ClockDep,
) -> UserRead:
    token = request.cookies.get(SESSION_COOKIE_NAME)
    if token is None:
        raise Unauthorized("Authentication required", code="unauthenticated")
    return await service.resolve_session(session, token=token, now=clock.now())


CurrentUserDep = Annotated[UserRead, Depends(get_current_user)]
