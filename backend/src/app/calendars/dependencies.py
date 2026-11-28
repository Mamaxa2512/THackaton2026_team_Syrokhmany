"""Service and infrastructure providers for the `calendars` domain."""

from typing import Annotated

from fastapi import Depends, Request

from app.calendars.providers import CalendarProviders
from app.calendars.service import CalendarService
from app.calendars.sync import CalendarSyncService
from app.core.dependencies import SessionDep


def get_calendar_service(session: SessionDep) -> CalendarService:
    return CalendarService(session)


def get_calendar_sync_service(session: SessionDep) -> CalendarSyncService:
    return CalendarSyncService(session)


def get_calendar_providers(request: Request) -> CalendarProviders:
    providers: CalendarProviders = request.app.state.calendar_providers
    return providers


CalendarServiceDep = Annotated[CalendarService, Depends(get_calendar_service)]
CalendarSyncServiceDep = Annotated[CalendarSyncService, Depends(get_calendar_sync_service)]
CalendarProvidersDep = Annotated[CalendarProviders, Depends(get_calendar_providers)]
