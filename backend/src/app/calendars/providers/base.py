"""The provider port and its internal DTOs.

Service code depends on this module only. Provider SDK or HTTP details stay
inside the adapters.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Protocol

from app.calendars.enums import CalendarProviderName
from app.calendars.exceptions import CalendarProviderUnavailable


class ProviderErrorKind(StrEnum):
    UNAUTHORIZED = "UNAUTHORIZED"
    FORBIDDEN = "FORBIDDEN"
    NOT_FOUND = "NOT_FOUND"
    CONFLICT = "CONFLICT"
    RATE_LIMITED = "RATE_LIMITED"
    SERVER_ERROR = "SERVER_ERROR"
    INVALID_GRANT = "INVALID_GRANT"
    INVALID_REQUEST = "INVALID_REQUEST"


@dataclass(frozen=True)
class OAuthCredentials:
    access_token: str
    refresh_token: str | None
    expires_in: int | None
    scopes: tuple[str, ...]
    account: str | None = None


@dataclass(frozen=True)
class CalendarEventPayload:
    """A plan slot translated into provider-neutral event fields."""

    ical_uid: str
    summary: str
    description: str
    location: str
    url: str
    start_at: datetime
    end_at: datetime
    timezone: str


@dataclass(frozen=True)
class ExternalEvent:
    id: str
    etag: str | None
    ical_uid: str


class CalendarProviderError(Exception):
    """A provider call failed. Messages never contain tokens or responses."""

    def __init__(
        self,
        kind: ProviderErrorKind,
        *,
        status_code: int | None = None,
        retry_after_seconds: int | None = None,
    ) -> None:
        super().__init__(kind.value)
        self.kind = kind
        self.status_code = status_code
        self.retry_after_seconds = retry_after_seconds

    @property
    def retryable(self) -> bool:
        return self.kind in (
            ProviderErrorKind.RATE_LIMITED,
            ProviderErrorKind.SERVER_ERROR,
        )

    @property
    def requires_reauth(self) -> bool:
        return self.kind in (
            ProviderErrorKind.UNAUTHORIZED,
            ProviderErrorKind.FORBIDDEN,
            ProviderErrorKind.INVALID_GRANT,
        )


class CalendarProvider(Protocol):
    """One OAuth calendar provider, behind a common contract."""

    provider: CalendarProviderName

    def authorization_url(self, *, state: str, code_challenge: str) -> str: ...

    async def exchange_code(self, *, code: str, code_verifier: str) -> OAuthCredentials: ...

    async def refresh(self, *, refresh_token: str) -> OAuthCredentials: ...

    async def revoke(self, *, token: str) -> None: ...

    async def ensure_calendar(
        self,
        *,
        access_token: str,
        external_calendar_id: str | None,
    ) -> str: ...

    async def find_event(
        self,
        *,
        access_token: str,
        calendar_id: str,
        ical_uid: str,
    ) -> ExternalEvent | None: ...

    async def create_event(
        self,
        *,
        access_token: str,
        calendar_id: str,
        payload: CalendarEventPayload,
    ) -> ExternalEvent: ...

    async def update_event(
        self,
        *,
        access_token: str,
        calendar_id: str,
        external_event_id: str,
        payload: CalendarEventPayload,
    ) -> ExternalEvent: ...

    async def delete_event(
        self,
        *,
        access_token: str,
        calendar_id: str,
        external_event_id: str,
    ) -> None: ...

    async def delete_calendar(self, *, access_token: str, calendar_id: str) -> None: ...


class CalendarProviders:
    """The configured adapters for one process."""

    def __init__(self, adapters: Mapping[CalendarProviderName, CalendarProvider]) -> None:
        self._adapters = dict(adapters)

    def get(self, provider: CalendarProviderName) -> CalendarProvider:
        adapter = self._adapters.get(provider)
        if adapter is None:
            raise CalendarProviderUnavailable(f"{provider.value} is not configured")
        return adapter

    def configured(self, provider: CalendarProviderName) -> bool:
        return provider in self._adapters
