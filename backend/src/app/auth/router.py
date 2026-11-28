"""HTTP endpoints for `auth`."""

from fastapi import APIRouter, Request, Response, status
from fastapi.responses import JSONResponse

from app.auth.constants import SESSION_COOKIE_NAME
from app.auth.dependencies import AuthServiceDep, CurrentUserDep
from app.auth.schemas import (
    SessionCreate,
    SessionRead,
    VerificationCodeCreate,
    VerificationCodeRead,
)
from app.auth.service import SessionRejected
from app.core.dependencies import (
    ClockDep,
    EmailSenderDep,
    RateLimiterDep,
    SettingsDep,
)
from app.users.schemas import UserRead

router = APIRouter(prefix="/auth", tags=["auth"])
me_router = APIRouter(prefix="/users", tags=["users"])


@router.post(
    "/verification-codes",
    status_code=status.HTTP_202_ACCEPTED,
    response_model=VerificationCodeRead,
)
async def create_verification_code(
    payload: VerificationCodeCreate,
    request: Request,
    auth_service: AuthServiceDep,
    clock: ClockDep,
    sender: EmailSenderDep,
    limiter: RateLimiterDep,
    settings: SettingsDep,
) -> VerificationCodeRead:
    expires_at = await auth_service.request_login_code(
        email=str(payload.email),
        ip=request.client.host if request.client else None,
        clock=clock,
        sender=sender,
        limiter=limiter,
        settings=settings,
    )
    return VerificationCodeRead(expires_at=expires_at)


@router.post(
    "/sessions",
    status_code=status.HTTP_201_CREATED,
    response_model=SessionRead,
)
async def create_session(
    payload: SessionCreate,
    request: Request,
    response: Response,
    auth_service: AuthServiceDep,
    clock: ClockDep,
    limiter: RateLimiterDep,
    settings: SettingsDep,
) -> SessionRead | JSONResponse:
    result = await auth_service.create_session(
        email=str(payload.email),
        code=payload.code,
        clock=clock,
        limiter=limiter,
        settings=settings,
        user_agent=request.headers.get("user-agent"),
        ip=request.client.host if request.client else None,
        current_token=request.cookies.get(SESSION_COOKIE_NAME),
    )
    if isinstance(result, SessionRejected):
        return JSONResponse(
            status_code=result.status_code,
            content={"error": {"code": result.code, "message": result.message}},
        )

    response.set_cookie(
        SESSION_COOKIE_NAME,
        result.token,
        max_age=settings.session_ttl_days * 24 * 60 * 60,
        path="/",
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
    )
    return SessionRead(user=result.user, expires_at=result.expires_at)


@router.delete("/sessions/current", status_code=status.HTTP_204_NO_CONTENT)
async def delete_current_session(
    request: Request,
    response: Response,
    auth_service: AuthServiceDep,
    clock: ClockDep,
    settings: SettingsDep,
) -> None:
    token = request.cookies.get(SESSION_COOKIE_NAME)
    if token is not None:
        await auth_service.revoke_current_session(
            token=token,
            now=clock.now(),
            user_agent=request.headers.get("user-agent"),
        )
    response.delete_cookie(
        SESSION_COOKIE_NAME,
        path="/",
        secure=settings.cookie_secure,
        httponly=True,
        samesite="lax",
    )


@router.delete("/sessions", status_code=status.HTTP_204_NO_CONTENT)
async def delete_all_sessions(
    user: CurrentUserDep,
    response: Response,
    auth_service: AuthServiceDep,
    clock: ClockDep,
    settings: SettingsDep,
) -> None:
    await auth_service.revoke_all_sessions(user_id=user.id, now=clock.now())
    response.delete_cookie(
        SESSION_COOKIE_NAME,
        path="/",
        secure=settings.cookie_secure,
        httponly=True,
        samesite="lax",
    )


@me_router.get("/me", response_model=UserRead)
async def read_current_user(user: CurrentUserDep) -> UserRead:
    return user
