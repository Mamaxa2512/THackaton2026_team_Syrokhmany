"""A stateful in-memory calendar provider for tests."""

from dataclasses import dataclass
from datetime import datetime, timedelta
from uuid import uuid4

from app.calendars.enums import CalendarProviderName
from app.calendars.providers import (
    CalendarEventPayload,
    CalendarProviderError,
    ExternalEvent,
    OAuthCredentials,
    ProviderErrorKind,
)


@dataclass
class StoredEvent:
    payload: CalendarEventPayload
    etag: str


class FakeCalendarProvider:
    def __init__(
        self,
        provider: CalendarProviderName,
        *,
        account: str = "attendee@example.com",
    ) -> None:
        self.provider = provider
        self.account = account
        self.calendar_id = f"{provider.value.lower()}-calendar"
        self.events: dict[str, StoredEvent] = {}
        self.by_uid: dict[str, str] = {}
        self.create_calls: list[CalendarEventPayload] = []
        self.update_calls: list[tuple[str, CalendarEventPayload]] = []
        self.delete_calls: list[str] = []
        self.ensure_calendar_calls = 0
        self.revoked_tokens: list[str] = []
        self.deleted_calendars: list[str] = []
        self.calls: list[str] = []
        self.access_token = "access-token-1"
        self.refresh_token = "refresh-token-1"
        self.exchange_error: CalendarProviderError | None = None
        self.refresh_error: CalendarProviderError | None = None
        self.create_error: CalendarProviderError | None = None
        self.authorize_url = f"https://{provider.value.lower()}.example/authorize"

    def authorization_url(self, *, state: str, code_challenge: str) -> str:
        return (
            f"{self.authorize_url}?state={state}&code_challenge={code_challenge}"
            "&code_challenge_method=S256"
        )

    async def exchange_code(self, *, code: str, code_verifier: str) -> OAuthCredentials:
        if self.exchange_error is not None:
            raise self.exchange_error
        return OAuthCredentials(
            access_token=self.access_token,
            refresh_token=self.refresh_token,
            expires_in=3600,
            scopes=("calendar",),
            account=self.account,
        )

    async def refresh(self, *, refresh_token: str) -> OAuthCredentials:
        if self.refresh_error is not None:
            raise self.refresh_error
        self.access_token = f"access-token-{uuid4().hex[:8]}"
        return OAuthCredentials(
            access_token=self.access_token,
            refresh_token=self.refresh_token,
            expires_in=3600,
            scopes=("calendar",),
            account=None,
        )

    async def revoke(self, *, token: str) -> None:
        self.calls.append("revoke")
        self.revoked_tokens.append(token)

    async def ensure_calendar(
        self,
        *,
        access_token: str,
        external_calendar_id: str | None,
    ) -> str:
        self.ensure_calendar_calls += 1
        return external_calendar_id or self.calendar_id

    async def find_event(
        self,
        *,
        access_token: str,
        calendar_id: str,
        ical_uid: str,
    ) -> ExternalEvent | None:
        event_id = self.by_uid.get(ical_uid)
        if event_id is None:
            return None
        return ExternalEvent(id=event_id, etag=self.events[event_id].etag, ical_uid=ical_uid)

    async def create_event(
        self,
        *,
        access_token: str,
        calendar_id: str,
        payload: CalendarEventPayload,
    ) -> ExternalEvent:
        if self.create_error is not None:
            raise self.create_error
        existing = self.by_uid.get(payload.ical_uid)
        if existing is not None:
            if self.provider is CalendarProviderName.GOOGLE:
                raise CalendarProviderError(ProviderErrorKind.CONFLICT, status_code=409)
            return ExternalEvent(
                id=existing, etag=self.events[existing].etag, ical_uid=payload.ical_uid
            )

        event_id = f"{self.provider.value.lower()}-{uuid4().hex[:8]}"
        etag = f"etag-{uuid4().hex[:8]}"
        self.events[event_id] = StoredEvent(payload=payload, etag=etag)
        self.by_uid[payload.ical_uid] = event_id
        self.create_calls.append(payload)
        return ExternalEvent(id=event_id, etag=etag, ical_uid=payload.ical_uid)

    async def update_event(
        self,
        *,
        access_token: str,
        calendar_id: str,
        external_event_id: str,
        payload: CalendarEventPayload,
    ) -> ExternalEvent:
        if external_event_id not in self.events:
            raise CalendarProviderError(ProviderErrorKind.NOT_FOUND, status_code=404)
        etag = f"etag-{uuid4().hex[:8]}"
        self.events[external_event_id] = StoredEvent(payload=payload, etag=etag)
        self.by_uid[payload.ical_uid] = external_event_id
        self.update_calls.append((external_event_id, payload))
        return ExternalEvent(id=external_event_id, etag=etag, ical_uid=payload.ical_uid)

    async def delete_event(
        self,
        *,
        access_token: str,
        calendar_id: str,
        external_event_id: str,
    ) -> None:
        stored = self.events.pop(external_event_id, None)
        if stored is None:
            raise CalendarProviderError(ProviderErrorKind.NOT_FOUND, status_code=404)
        self.by_uid.pop(stored.payload.ical_uid, None)
        self.delete_calls.append(external_event_id)

    async def delete_calendar(self, *, access_token: str, calendar_id: str) -> None:
        self.calls.append("delete_calendar")
        self.deleted_calendars.append(calendar_id)

    def remove_externally(self, ical_uid: str) -> None:
        event_id = self.by_uid.pop(ical_uid)
        self.events.pop(event_id)


def expired_credentials(provider: FakeCalendarProvider) -> None:
    provider.access_token = "expired-access-token"


def token_expiry(now: datetime) -> datetime:
    return now - timedelta(seconds=1)
