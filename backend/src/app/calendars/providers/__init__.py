"""Provider adapters and the process-wide registry."""

from app.calendars.enums import CalendarProviderName
from app.calendars.providers.base import (
    CalendarEventPayload,
    CalendarProvider,
    CalendarProviderError,
    CalendarProviders,
    ExternalEvent,
    OAuthCredentials,
    ProviderErrorKind,
)
from app.calendars.providers.google import GoogleCalendarConfig, GoogleCalendarProvider
from app.calendars.providers.microsoft import (
    MicrosoftCalendarConfig,
    MicrosoftCalendarProvider,
)
from app.core.config import Settings

__all__ = [
    "CalendarEventPayload",
    "CalendarProvider",
    "CalendarProviderError",
    "CalendarProviders",
    "ExternalEvent",
    "OAuthCredentials",
    "ProviderErrorKind",
    "build_calendar_providers",
]


def build_calendar_providers(settings: Settings) -> CalendarProviders:
    """Create adapters only for providers that have credentials configured."""
    adapters: dict[CalendarProviderName, CalendarProvider] = {}

    if settings.google_client_id and settings.google_client_secret:
        adapters[CalendarProviderName.GOOGLE] = GoogleCalendarProvider(
            GoogleCalendarConfig(
                client_id=settings.google_client_id,
                client_secret=settings.google_client_secret,
                redirect_uri=settings.google_redirect_uri,
                calendar_name=settings.calendar_app_calendar_name,
            )
        )

    if settings.microsoft_client_id and settings.microsoft_client_secret:
        adapters[CalendarProviderName.MICROSOFT] = MicrosoftCalendarProvider(
            MicrosoftCalendarConfig(
                client_id=settings.microsoft_client_id,
                client_secret=settings.microsoft_client_secret,
                tenant_id=settings.microsoft_tenant_id,
                redirect_uri=settings.microsoft_redirect_uri,
                calendar_name=settings.calendar_app_calendar_name,
            )
        )

    return CalendarProviders(adapters)
