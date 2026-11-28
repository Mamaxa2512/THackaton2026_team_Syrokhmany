"""Google Calendar adapter (Authorization Code + PKCE)."""

from dataclasses import dataclass
from datetime import UTC
from typing import Any, cast
from urllib.parse import quote, urlencode

import httpx

from app.calendars.enums import CalendarProviderName
from app.calendars.providers.base import (
    CalendarEventPayload,
    CalendarProviderError,
    ExternalEvent,
    OAuthCredentials,
    ProviderErrorKind,
)
from app.calendars.providers.http import raise_for_oauth_error, raise_for_provider_error

AUTHORIZATION_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
REVOKE_URL = "https://oauth2.googleapis.com/revoke"
USERINFO_URL = "https://openidconnect.googleapis.com/v1/userinfo"
CALENDAR_API = "https://www.googleapis.com/calendar/v3"

SCOPES = (
    "openid",
    "email",
    "profile",
    "https://www.googleapis.com/auth/calendar.app.created",
)


@dataclass(frozen=True)
class GoogleCalendarConfig:
    client_id: str
    client_secret: str
    redirect_uri: str
    calendar_name: str = "Event Experience — My Plan"


def _json_object(response: httpx.Response) -> dict[str, Any]:
    try:
        payload = response.json()
    except ValueError:
        return {}
    return cast(dict[str, Any], payload) if isinstance(payload, dict) else {}


def _calendar_path(calendar_id: str) -> str:
    return quote(calendar_id, safe="")


class GoogleCalendarProvider:
    provider = CalendarProviderName.GOOGLE

    def __init__(
        self,
        config: GoogleCalendarConfig,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._config = config
        self._transport = transport

    def _client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(timeout=30.0, transport=self._transport)

    @staticmethod
    def _bearer(access_token: str) -> dict[str, str]:
        return {"Authorization": f"Bearer {access_token}"}

    def authorization_url(self, *, state: str, code_challenge: str) -> str:
        params = {
            "client_id": self._config.client_id,
            "redirect_uri": self._config.redirect_uri,
            "response_type": "code",
            "scope": " ".join(SCOPES),
            "access_type": "offline",
            "prompt": "consent",
            "include_granted_scopes": "true",
            "state": state,
            "code_challenge": code_challenge,
            "code_challenge_method": "S256",
        }
        return f"{AUTHORIZATION_URL}?{urlencode(params)}"

    async def _credentials_from_response(
        self,
        payload: dict[str, Any],
        *,
        fallback_refresh_token: str | None = None,
    ) -> OAuthCredentials:
        access_token = payload.get("access_token")
        if not isinstance(access_token, str) or not access_token:
            raise CalendarProviderError(ProviderErrorKind.INVALID_REQUEST)

        refresh_token = payload.get("refresh_token")
        if not isinstance(refresh_token, str):
            refresh_token = fallback_refresh_token

        expires_in = payload.get("expires_in")
        scope = payload.get("scope")
        return OAuthCredentials(
            access_token=access_token,
            refresh_token=refresh_token,
            expires_in=expires_in if isinstance(expires_in, int) else None,
            scopes=tuple(scope.split()) if isinstance(scope, str) else SCOPES,
        )

    async def _account_email(self, client: httpx.AsyncClient, access_token: str) -> str | None:
        response = await client.get(USERINFO_URL, headers=self._bearer(access_token))
        raise_for_provider_error(response)
        payload = _json_object(response)
        email = payload.get("email")
        return email if isinstance(email, str) and email else None

    async def exchange_code(self, *, code: str, code_verifier: str) -> OAuthCredentials:
        data = {
            "code": code,
            "client_id": self._config.client_id,
            "client_secret": self._config.client_secret,
            "redirect_uri": self._config.redirect_uri,
            "grant_type": "authorization_code",
            "code_verifier": code_verifier,
        }
        async with self._client() as client:
            response = await client.post(TOKEN_URL, data=data)
            raise_for_oauth_error(response)
            credentials = await self._credentials_from_response(_json_object(response))
            account = await self._account_email(client, credentials.access_token)
            return OAuthCredentials(
                access_token=credentials.access_token,
                refresh_token=credentials.refresh_token,
                expires_in=credentials.expires_in,
                scopes=credentials.scopes,
                account=account,
            )

    async def refresh(self, *, refresh_token: str) -> OAuthCredentials:
        data = {
            "client_id": self._config.client_id,
            "client_secret": self._config.client_secret,
            "refresh_token": refresh_token,
            "grant_type": "refresh_token",
        }
        async with self._client() as client:
            response = await client.post(TOKEN_URL, data=data)
            raise_for_oauth_error(response)
            return await self._credentials_from_response(
                _json_object(response),
                fallback_refresh_token=refresh_token,
            )

    async def revoke(self, *, token: str) -> None:
        async with self._client() as client:
            response = await client.post(REVOKE_URL, data={"token": token})
            raise_for_oauth_error(response)

    async def ensure_calendar(
        self,
        *,
        access_token: str,
        external_calendar_id: str | None,
    ) -> str:
        if external_calendar_id:
            return external_calendar_id

        body = {
            "summary": self._config.calendar_name,
            "description": "Your personal plan, synced by Event Experience.",
            "timeZone": "UTC",
        }
        async with self._client() as client:
            response = await client.post(
                f"{CALENDAR_API}/calendars",
                headers=self._bearer(access_token),
                json=body,
            )
            raise_for_provider_error(response)
            calendar_id = _json_object(response).get("id")
            if not isinstance(calendar_id, str) or not calendar_id:
                raise CalendarProviderError(ProviderErrorKind.INVALID_REQUEST)
            return calendar_id

    @staticmethod
    def _event_body(payload: CalendarEventPayload, *, include_uid: bool) -> dict[str, Any]:
        body: dict[str, Any] = {
            "summary": payload.summary,
            "description": payload.description,
            "location": payload.location,
            "start": {
                "dateTime": payload.start_at.astimezone(UTC).isoformat(),
                "timeZone": "UTC",
            },
            "end": {
                "dateTime": payload.end_at.astimezone(UTC).isoformat(),
                "timeZone": "UTC",
            },
            # The app sends its own email/push notifications.
            "reminders": {"useDefault": False},
            "extendedProperties": {"private": {"managedBy": "event-experience"}},
        }
        if payload.url:
            body["source"] = {"title": "Event Experience", "url": payload.url}
        if include_uid:
            body["iCalUID"] = payload.ical_uid
        return body

    @staticmethod
    def _external_event(payload: dict[str, Any], *, fallback_uid: str) -> ExternalEvent:
        event_id = payload.get("id")
        if not isinstance(event_id, str) or not event_id:
            raise CalendarProviderError(ProviderErrorKind.INVALID_REQUEST)
        etag = payload.get("etag")
        ical_uid = payload.get("iCalUID")
        return ExternalEvent(
            id=event_id,
            etag=etag if isinstance(etag, str) else None,
            ical_uid=ical_uid if isinstance(ical_uid, str) else fallback_uid,
        )

    async def find_event(
        self,
        *,
        access_token: str,
        calendar_id: str,
        ical_uid: str,
    ) -> ExternalEvent | None:
        params = {"iCalUID": ical_uid, "maxResults": "1", "showDeleted": "false"}
        async with self._client() as client:
            response = await client.get(
                f"{CALENDAR_API}/calendars/{_calendar_path(calendar_id)}/events",
                headers=self._bearer(access_token),
                params=params,
            )
            if response.status_code in (404, 410):
                return None
            raise_for_provider_error(response)
            items = _json_object(response).get("items")
            if not isinstance(items, list) or not items:
                return None
            first = items[0]
            if not isinstance(first, dict):
                return None
            return self._external_event(first, fallback_uid=ical_uid)

    async def create_event(
        self,
        *,
        access_token: str,
        calendar_id: str,
        payload: CalendarEventPayload,
    ) -> ExternalEvent:
        body = self._event_body(payload, include_uid=True)
        async with self._client() as client:
            response = await client.post(
                f"{CALENDAR_API}/calendars/{_calendar_path(calendar_id)}/events/import",
                headers=self._bearer(access_token),
                json=body,
            )
            if response.status_code == 409:
                existing = await self.find_event(
                    access_token=access_token,
                    calendar_id=calendar_id,
                    ical_uid=payload.ical_uid,
                )
                if existing is not None:
                    return await self.update_event(
                        access_token=access_token,
                        calendar_id=calendar_id,
                        external_event_id=existing.id,
                        payload=payload,
                    )
            raise_for_provider_error(response)
            return self._external_event(_json_object(response), fallback_uid=payload.ical_uid)

    async def update_event(
        self,
        *,
        access_token: str,
        calendar_id: str,
        external_event_id: str,
        payload: CalendarEventPayload,
    ) -> ExternalEvent:
        body = self._event_body(payload, include_uid=False)
        async with self._client() as client:
            response = await client.patch(
                f"{CALENDAR_API}/calendars/{_calendar_path(calendar_id)}"
                f"/events/{quote(external_event_id, safe='')}",
                headers=self._bearer(access_token),
                json=body,
            )
            raise_for_provider_error(response)
            return self._external_event(_json_object(response), fallback_uid=payload.ical_uid)

    async def delete_event(
        self,
        *,
        access_token: str,
        calendar_id: str,
        external_event_id: str,
    ) -> None:
        async with self._client() as client:
            response = await client.delete(
                f"{CALENDAR_API}/calendars/{_calendar_path(calendar_id)}"
                f"/events/{quote(external_event_id, safe='')}",
                headers=self._bearer(access_token),
            )
            if response.status_code in (404, 410):
                return
            raise_for_provider_error(response)

    async def delete_calendar(self, *, access_token: str, calendar_id: str) -> None:
        async with self._client() as client:
            response = await client.delete(
                f"{CALENDAR_API}/calendars/{_calendar_path(calendar_id)}",
                headers=self._bearer(access_token),
            )
            if response.status_code in (404, 410):
                return
            raise_for_provider_error(response)
