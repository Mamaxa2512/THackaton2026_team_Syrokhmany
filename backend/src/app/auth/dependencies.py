"""Dependencies for the `auth` domain."""

from typing import Annotated

from fastapi import Depends, Request

from app.auth.constants import SESSION_COOKIE_NAME
from app.auth.service import AuthService
from app.core.dependencies import ClockDep, SessionDep
from app.core.errors import Unauthorized
from app.users.schemas import UserRead


def get_auth_service(session: SessionDep) -> AuthService:
    return AuthService(session)


AuthServiceDep = Annotated[AuthService, Depends(get_auth_service)]


async def get_current_user(
    request: Request,
    auth_service: AuthServiceDep,
    clock: ClockDep,
) -> UserRead:
    token = request.cookies.get(SESSION_COOKIE_NAME)
    if token is None:
        raise Unauthorized("Authentication required", code="unauthenticated")
    return await auth_service.resolve_session(token=token, now=clock.now())


CurrentUserDep = Annotated[UserRead, Depends(get_current_user)]
