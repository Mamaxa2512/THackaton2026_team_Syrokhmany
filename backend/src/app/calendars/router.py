"""HTTP endpoints for calendar connections and sync jobs."""

import logging
from typing import Annotated
from urllib.parse import urlencode
from uuid import UUID

from fastapi import APIRouter, Query, Request, Response, status
from fastapi.responses import RedirectResponse

from app.auth.constants import SESSION_COOKIE_NAME
from app.auth.dependencies import AuthServiceDep, CurrentUserDep
from app.calendars.dependencies import (
    CalendarProvidersDep,
    CalendarServiceDep,
)
from app.calendars.enums import CalendarProviderName
from app.calendars.exceptions import InvalidOAuthState
from app.calendars.providers import CalendarProviderError
from app.calendars.schemas import (
    CalendarAuthorization,
    CalendarConnectionCreate,
    CalendarConnectionRead,
    CalendarConnectionUpdate,
    CalendarSyncAccepted,
    CalendarSyncCreate,
)
from app.core.config import Settings
from app.core.dependencies import ClockDep, RateLimiterDep, SettingsDep
from app.core.errors import AppError
from app.core.ratelimit import CALENDAR_CALLBACK_PER_IP, CALENDAR_SYNC_PER_USER

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/users/me/calendar-connections", tags=["calendars"])
sync_router = APIRouter(prefix="/users/me/calendar-syncs", tags=["calendars"])
callback_router = APIRouter(prefix="/calendar-connections", tags=["calendars"])


def _provider_from_path(value: str) -> CalendarProviderName:
    try:
        return CalendarProviderName(value.upper())
    except ValueError as exc:
        raise InvalidOAuthState("Unknown calendar provider") from exc


def _redirect(
    settings: Settings,
    *,
    outcome: str,
    reason: str | None = None,
) -> RedirectResponse:
    query = {"calendar": outcome}
    if reason:
        query["reason"] = reason
    return RedirectResponse(
        url=f"{settings.app_url.rstrip('/')}/profile?{urlencode(query)}",
        status_code=status.HTTP_303_SEE_OTHER,
    )


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=CalendarAuthorization,
    summary="Start a calendar OAuth connection",
)
async def start_connection(
    payload: CalendarConnectionCreate,
    request: Request,
    user: CurrentUserDep,
    service: CalendarServiceDep,
    providers: CalendarProvidersDep,
    clock: ClockDep,
    settings: SettingsDep,
    limiter: RateLimiterDep,
) -> CalendarAuthorization:
    authorization_url = await service.start_connection(
        user_id=user.id,
        provider_name=payload.provider,
        clock=clock,
        settings=settings,
        providers=providers,
        limiter=limiter,
        ip=request.client.host if request.client else None,
    )
    return CalendarAuthorization(authorization_url=authorization_url)


@router.get(
    "",
    response_model=list[CalendarConnectionRead],
    summary="List the current user's calendar connections",
)
async def list_connections(
    user: CurrentUserDep,
    service: CalendarServiceDep,
) -> list[CalendarConnectionRead]:
    return await service.list_connections(user.id)


@router.patch(
    "/{connection_id}",
    response_model=CalendarConnectionRead,
    summary="Enable or disable calendar sync",
)
async def update_connection(
    connection_id: UUID,
    payload: CalendarConnectionUpdate,
    user: CurrentUserDep,
    service: CalendarServiceDep,
    clock: ClockDep,
) -> CalendarConnectionRead:
    return await service.set_sync_enabled(
        user_id=user.id,
        connection_id=connection_id,
        sync_enabled=payload.sync_enabled,
        now=clock.now(),
    )


@router.delete(
    "/{connection_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Disconnect a calendar and revoke its token",
)
async def disconnect(
    connection_id: UUID,
    user: CurrentUserDep,
    service: CalendarServiceDep,
    providers: CalendarProvidersDep,
    clock: ClockDep,
    settings: SettingsDep,
    delete_calendar: Annotated[bool, Query(alias="deleteCalendar")] = False,
) -> Response:
    await service.disconnect(
        user_id=user.id,
        connection_id=connection_id,
        delete_calendar=delete_calendar,
        now=clock.now(),
        settings=settings,
        providers=providers,
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@callback_router.get(
    "/callback/{provider}",
    summary="OAuth callback for Google or Microsoft",
    responses={303: {"description": "Redirect back to the profile page"}},
)
async def oauth_callback(
    provider: str,
    request: Request,
    service: CalendarServiceDep,
    providers: CalendarProvidersDep,
    auth_service: AuthServiceDep,
    clock: ClockDep,
    settings: SettingsDep,
    limiter: RateLimiterDep,
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
) -> RedirectResponse:
    try:
        limiter.check(
            key=f"calendar:callback:ip:{request.client.host if request.client else 'unknown'}",
            rule=CALENDAR_CALLBACK_PER_IP,
        )
        if error is not None:
            raise InvalidOAuthState("The provider rejected the authorization")
        if not code or not state:
            raise InvalidOAuthState("The callback is missing code or state")

        token = request.cookies.get(SESSION_COOKIE_NAME)
        if token is None:
            raise InvalidOAuthState("The callback is not bound to a session")
        current_user = await auth_service.resolve_session(token=token, now=clock.now())

        await service.complete_connection(
            provider_name=_provider_from_path(provider),
            state=state,
            code=code,
            clock=clock,
            settings=settings,
            providers=providers,
            expected_user_id=current_user.id,
        )
    except AppError as exc:
        logger.info("calendar OAuth callback rejected", extra={"code": exc.code})
        return _redirect(settings, outcome="error", reason=exc.code)
    except CalendarProviderError as exc:
        logger.info(
            "calendar OAuth provider call failed",
            extra={"provider_error": exc.kind.value},
        )
        return _redirect(settings, outcome="error", reason="provider_error")
    except Exception:
        logger.exception("unexpected calendar OAuth callback failure")
        return _redirect(settings, outcome="error", reason="unexpected_error")

    return _redirect(settings, outcome="connected")


@sync_router.post(
    "",
    status_code=status.HTTP_202_ACCEPTED,
    response_model=CalendarSyncAccepted,
    summary="Queue a reconcile for one connection",
)
async def create_sync(
    payload: CalendarSyncCreate,
    user: CurrentUserDep,
    service: CalendarServiceDep,
    clock: ClockDep,
    limiter: RateLimiterDep,
) -> CalendarSyncAccepted:
    limiter.check(key=f"calendar:sync:user:{user.id}", rule=CALENDAR_SYNC_PER_USER)
    job = await service.enqueue_sync(
        user_id=user.id,
        connection_id=payload.connection_id,
        now=clock.now(),
    )
    return CalendarSyncAccepted(job_id=job.id)
