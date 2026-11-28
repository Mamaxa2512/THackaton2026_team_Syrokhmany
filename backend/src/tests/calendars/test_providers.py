import json
from datetime import UTC, datetime
from urllib.parse import parse_qs, unquote, urlparse
from zoneinfo import ZoneInfo

import httpx
import pytest

from app.calendars.providers import (
    CalendarEventPayload,
    CalendarProviderError,
    ProviderErrorKind,
)
from app.calendars.providers.google import GoogleCalendarConfig, GoogleCalendarProvider
from app.calendars.providers.microsoft import (
    MicrosoftCalendarConfig,
    MicrosoftCalendarProvider,
)

UID = "agenda-item-00000000-0000-0000-0000-000000000001@event-experience"


def _payload(*, start_at: datetime | None = None) -> CalendarEventPayload:
    start = start_at or datetime(2026, 5, 1, 9, 0, tzinfo=UTC)
    return CalendarEventPayload(
        ical_uid=UID,
        summary="Opening keynote",
        description="A talk",
        location="Room A",
        url="https://events.example/my-plan",
        start_at=start,
        end_at=start.replace(hour=10),
        timezone="UTC",
    )


def _google(handler) -> GoogleCalendarProvider:
    return GoogleCalendarProvider(
        GoogleCalendarConfig(
            client_id="client-id",
            client_secret="client-secret",
            redirect_uri="https://api.example/callback/google",
        ),
        transport=httpx.MockTransport(handler),
    )


def _microsoft(handler) -> MicrosoftCalendarProvider:
    return MicrosoftCalendarProvider(
        MicrosoftCalendarConfig(
            client_id="client-id",
            client_secret="client-secret",
            tenant_id="telekom.example",
            redirect_uri="https://api.example/callback/microsoft",
        ),
        transport=httpx.MockTransport(handler),
    )


def test_google_authorization_url_requests_offline_consent_and_pkce() -> None:
    provider = _google(lambda request: httpx.Response(500))

    url = provider.authorization_url(state="state-1", code_challenge="challenge-1")

    query = parse_qs(urlparse(url).query)
    assert query["access_type"] == ["offline"]
    assert query["prompt"] == ["consent"]
    assert query["code_challenge_method"] == ["S256"]
    assert "calendar.app.created" in query["scope"][0]
    assert query["state"] == ["state-1"]


async def test_google_import_uses_ical_uid_and_disables_reminders() -> None:
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["path"] = request.url.path
        captured["body"] = json.loads(request.content)
        return httpx.Response(
            200,
            json={"id": "event-1", "etag": "etag-1", "iCalUID": UID},
        )

    provider = _google(handler)

    event = await provider.create_event(
        access_token="access",
        calendar_id="calendar@example.com",
        payload=_payload(),
    )

    assert event.id == "event-1"
    path = captured["path"]
    assert isinstance(path, str)
    assert unquote(path).endswith("/calendars/calendar@example.com/events/import")
    body = captured["body"]
    assert isinstance(body, dict)
    assert body["iCalUID"] == UID
    assert body["reminders"] == {"useDefault": False}
    assert "attendees" not in body


async def test_google_conflict_resolves_by_uid_and_patches_the_existing_event() -> None:
    calls: list[tuple[str, str]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append((request.method, request.url.path))
        if request.method == "POST":
            return httpx.Response(409, json={"error": {"code": 409}})
        if request.method == "GET":
            return httpx.Response(
                200,
                json={"items": [{"id": "existing", "etag": "etag-1", "iCalUID": UID}]},
            )
        return httpx.Response(200, json={"id": "existing", "etag": "etag-2", "iCalUID": UID})

    provider = _google(handler)

    event = await provider.create_event(
        access_token="access",
        calendar_id="calendar",
        payload=_payload(),
    )

    assert event.id == "existing"
    assert event.etag == "etag-2"
    assert ("GET", "/calendar/v3/calendars/calendar/events") in calls
    assert ("PATCH", "/calendar/v3/calendars/calendar/events/existing") in calls


async def test_google_maps_401_and_429_errors() -> None:
    provider = _google(lambda request: httpx.Response(401))

    with pytest.raises(CalendarProviderError) as unauthorized:
        await provider.find_event(
            access_token="access",
            calendar_id="calendar",
            ical_uid=UID,
        )
    assert unauthorized.value.kind is ProviderErrorKind.UNAUTHORIZED

    rate_limited = _google(lambda request: httpx.Response(429, headers={"Retry-After": "12"}))
    with pytest.raises(CalendarProviderError) as limited:
        await rate_limited.create_event(
            access_token="access",
            calendar_id="calendar",
            payload=_payload(),
        )
    assert limited.value.kind is ProviderErrorKind.RATE_LIMITED
    assert limited.value.retry_after_seconds == 12


def test_microsoft_authorization_url_uses_the_configured_tenant() -> None:
    provider = _microsoft(lambda request: httpx.Response(500))

    url = provider.authorization_url(state="state-1", code_challenge="challenge-1")

    assert url.startswith("https://login.microsoftonline.com/telekom.example/oauth2/v2.0/authorize")
    query = parse_qs(urlparse(url).query)
    assert query["code_challenge_method"] == ["S256"]
    assert "Calendars.ReadWrite" in query["scope"][0]
    assert "offline_access" in query["scope"][0]


async def test_microsoft_create_sends_no_attendees_and_disables_reminders() -> None:
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["path"] = request.url.path
        captured["body"] = json.loads(request.content)
        return httpx.Response(201, json={"id": "event-1", "iCalUId": UID})

    provider = _microsoft(handler)

    event = await provider.create_event(
        access_token="access",
        calendar_id="calendar-1",
        payload=_payload(),
    )

    assert event.id == "event-1"
    assert captured["path"] == "/v1.0/me/calendars/calendar-1/events"
    body = captured["body"]
    assert isinstance(body, dict)
    assert body["isReminderOn"] is False
    assert body["responseRequested"] is False
    assert body["transactionId"] == UID
    assert body["start"] == {"dateTime": "2026-05-01T09:00:00", "timeZone": "UTC"}
    assert "attendees" not in body


async def test_microsoft_reuses_an_existing_app_calendar() -> None:
    calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request.method)
        return httpx.Response(200, json={"value": [{"id": "existing-calendar"}]})

    provider = _microsoft(handler)

    calendar_id = await provider.ensure_calendar(
        access_token="access",
        external_calendar_id=None,
    )

    assert calendar_id == "existing-calendar"
    assert calls == ["GET"]


async def test_google_converts_dst_local_times_to_utc() -> None:
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["body"] = json.loads(request.content)
        return httpx.Response(200, json={"id": "event-1", "iCalUID": UID})

    provider = _google(handler)
    local_start = datetime(2026, 3, 29, 1, 30, tzinfo=ZoneInfo("Europe/Berlin"))

    await provider.create_event(
        access_token="access",
        calendar_id="calendar",
        payload=_payload(start_at=local_start),
    )

    body = captured["body"]
    assert isinstance(body, dict)
    assert body["start"]["dateTime"].startswith("2026-03-29T00:30:00")
    assert body["start"]["timeZone"] == "UTC"
