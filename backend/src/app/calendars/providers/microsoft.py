"""Microsoft Graph calendar adapter (Authorization Code + PKCE)."""

from dataclasses import dataclass
from datetime import UTC, datetime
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

GRAPH_API = "https://graph.microsoft.com/v1.0"

SCOPES = (
    "openid",
    "profile",
    "email",
    "offline_access",
    "https://graph.microsoft.com/Calendars.ReadWrite",
)


@dataclass(frozen=True)
class MicrosoftCalendarConfig:
    client_id: str
    client_secret: str
    tenant_id: str
    redirect_uri: str
    calendar_name: str = "Event Experience — My Plan"

    @property
    def authorize_url(self) -> str:
        return (
            f"https://login.microsoftonline.com/{quote(self.tenant_id, safe='')}"
            "/oauth2/v2.0/authorize"
        )

    @property
    def token_url(self) -> str:
        return (
            f"https://login.microsoftonline.com/{quote(self.tenant_id, safe='')}/oauth2/v2.0/token"
        )


def _json_object(response: httpx.Response) -> dict[str, Any]:
    try:
        payload = response.json()
    except ValueError:
        return {}
    return cast(dict[str, Any], payload) if isinstance(payload, dict) else {}


def _graph_path(value: str) -> str:
    return quote(value, safe="")


def _graph_datetime(value: datetime) -> str:
    """Graph expects local wall-clock time plus a separate timeZone."""
    return value.astimezone(UTC).replace(tzinfo=None).isoformat(timespec="seconds")


class MicrosoftCalendarProvider:
    provider = CalendarProviderName.MICROSOFT

    def __init__(
        self,
        config: MicrosoftCalendarConfig,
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
            "response_mode": "query",
            "scope": " ".join(SCOPES),
            "state": state,
            "code_challenge": code_challenge,
            "code_challenge_method": "S256",
        }
        return f"{self._config.authorize_url}?{urlencode(params)}"

    @staticmethod
    def _credentials_from_response(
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
        response = await client.get(
            f"{GRAPH_API}/me",
            headers=self._bearer(access_token),
            params={"$select": "id,mail,userPrincipalName"},
        )
        raise_for_provider_error(response)
        payload = _json_object(response)
        for key in ("mail", "userPrincipalName", "id"):
            value = payload.get(key)
            if isinstance(value, str) and value:
                return value
        return None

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
            response = await client.post(self._config.token_url, data=data)
            raise_for_oauth_error(response)
            credentials = self._credentials_from_response(_json_object(response))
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
            response = await client.post(self._config.token_url, data=data)
            raise_for_oauth_error(response)
            return self._credentials_from_response(
                _json_object(response),
                fallback_refresh_token=refresh_token,
            )

    async def revoke(self, *, token: str) -> None:
        """Graph has no per-token revoke endpoint.

        Disconnect clears the encrypted tokens locally, which stops all
        further sync. The user can also remove the app in their Microsoft
        account; Graph then returns `invalid_grant` on the next refresh.
        """

    async def ensure_calendar(
        self,
        *,
        access_token: str,
        external_calendar_id: str | None,
    ) -> str:
        if external_calendar_id:
            return external_calendar_id

        async with self._client() as client:
            existing = await self._find_calendar_by_name(client, access_token)
            if existing is not None:
                return existing

            response = await client.post(
                f"{GRAPH_API}/me/calendars",
                headers=self._bearer(access_token),
                json={"name": self._config.calendar_name},
            )
            raise_for_provider_error(response)
            calendar_id = _json_object(response).get("id")
            if not isinstance(calendar_id, str) or not calendar_id:
                raise CalendarProviderError(ProviderErrorKind.INVALID_REQUEST)
            return calendar_id

    async def _find_calendar_by_name(
        self,
        client: httpx.AsyncClient,
        access_token: str,
    ) -> str | None:
        response = await client.get(
            f"{GRAPH_API}/me/calendars",
            headers=self._bearer(access_token),
            params={"$filter": f"name eq '{self._config.calendar_name}'", "$top": "1"},
        )
        if response.status_code == 400:
            # Some tenants reject filtering here; creation is still safe enough
            # because the external id is stored immediately after creation.
            return None
        raise_for_provider_error(response)
        items = _json_object(response).get("value")
        if not isinstance(items, list) or not items:
            return None
        first = items[0]
        if not isinstance(first, dict):
            return None
        calendar_id = first.get("id")
        return calendar_id if isinstance(calendar_id, str) and calendar_id else None

    @staticmethod
    def _event_body(payload: CalendarEventPayload, *, include_transaction: bool) -> dict[str, Any]:
        body: dict[str, Any] = {
            "subject": payload.summary,
            "body": {"contentType": "text", "content": payload.description},
            "start": {"dateTime": _graph_datetime(payload.start_at), "timeZone": "UTC"},
            "end": {"dateTime": _graph_datetime(payload.end_at), "timeZone": "UTC"},
            "isReminderOn": False,
            "reminderMinutesBeforeStart": 0,
            "showAs": "busy",
            "responseRequested": False,
        }
        if payload.location:
            body["location"] = {"displayName": payload.location}
        if include_transaction:
            # Deterministic retry key; no attendees, so Graph sends no invites.
            body["transactionId"] = payload.ical_uid
        return body

    @staticmethod
    def _external_event(payload: dict[str, Any], *, fallback_uid: str) -> ExternalEvent:
        event_id = payload.get("id")
        if not isinstance(event_id, str) or not event_id:
            raise CalendarProviderError(ProviderErrorKind.INVALID_REQUEST)
        etag = payload.get("@odata.etag") or payload.get("etag")
        ical_uid = payload.get("iCalUId")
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
        # `iCalUId` is read-only and not reliably filterable in Graph.
        return None

    async def create_event(
        self,
        *,
        access_token: str,
        calendar_id: str,
        payload: CalendarEventPayload,
    ) -> ExternalEvent:
        body = self._event_body(payload, include_transaction=True)
        async with self._client() as client:
            response = await client.post(
                f"{GRAPH_API}/me/calendars/{_graph_path(calendar_id)}/events",
                headers=self._bearer(access_token),
                json=body,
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
        body = self._event_body(payload, include_transaction=False)
        async with self._client() as client:
            response = await client.patch(
                f"{GRAPH_API}/me/calendars/{_graph_path(calendar_id)}"
                f"/events/{_graph_path(external_event_id)}",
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
                f"{GRAPH_API}/me/calendars/{_graph_path(calendar_id)}"
                f"/events/{_graph_path(external_event_id)}",
                headers=self._bearer(access_token),
            )
            if response.status_code in (404, 410):
                return
            raise_for_provider_error(response)

    async def delete_calendar(self, *, access_token: str, calendar_id: str) -> None:
        async with self._client() as client:
            response = await client.delete(
                f"{GRAPH_API}/me/calendars/{_graph_path(calendar_id)}",
                headers=self._bearer(access_token),
            )
            if response.status_code in (404, 410):
                return
            raise_for_provider_error(response)
