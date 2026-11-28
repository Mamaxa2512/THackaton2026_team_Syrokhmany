from urllib.parse import parse_qs, urlparse

from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.calendars.enums import CalendarConnectionStatus, CalendarProviderName
from app.calendars.models import CalendarConnection, CalendarOAuthState
from app.calendars.providers import CalendarProviderError, ProviderErrorKind
from app.calendars.service import hash_state
from tests.calendars.fakes import FakeCalendarProvider
from tests.calendars.helpers import connect_through_callback, start_oauth, state_from_url
from tests.factories import create_user
from tests.utils import assert_response, sign_in


async def test_start_requires_authentication(client: AsyncClient) -> None:
    response = await client.post(
        "/api/v1/users/me/calendar-connections",
        json={"provider": "GOOGLE"},
    )

    assert_response(response, 401)


async def test_start_returns_a_pkce_url_and_stores_only_a_state_hash(
    client: AsyncClient,
    db_session: AsyncSession,
    google: FakeCalendarProvider,
) -> None:
    user = await create_user(db_session)
    await sign_in(client, db_session, user)

    response = await client.post(
        "/api/v1/users/me/calendar-connections",
        json={"provider": "GOOGLE"},
    )

    assert_response(response, 201)
    url = response.json()["authorizationUrl"]
    assert url.startswith(google.authorize_url)
    query = parse_qs(urlparse(url).query)
    assert query["code_challenge_method"] == ["S256"]
    assert query["code_challenge"]

    state = query["state"][0]
    stored = await db_session.scalar(select(CalendarOAuthState))
    assert stored is not None
    assert stored.state_hash == hash_state(state)
    assert state not in stored.state_hash
    assert stored.code_verifier_enc.startswith("gAAAA")


async def test_callback_creates_an_encrypted_active_connection(
    client: AsyncClient,
    db_session: AsyncSession,
    google: FakeCalendarProvider,
) -> None:
    user = await create_user(db_session)

    response = await connect_through_callback(
        client,
        db_session,
        user,
        provider=CalendarProviderName.GOOGLE,
    )

    assert_response(response, 303)
    assert response.headers["location"].endswith("/profile?calendar=connected")

    connection = await db_session.scalar(select(CalendarConnection))
    assert connection is not None
    assert connection.status == CalendarConnectionStatus.ACTIVE
    assert connection.provider_account_id == google.account
    assert connection.access_token_enc is not None
    assert connection.access_token_enc != google.access_token
    assert google.access_token not in connection.access_token_enc

    listed = await client.get("/api/v1/users/me/calendar-connections")
    assert_response(listed, 200)
    assert listed.json()[0]["account"] == google.account
    assert google.access_token not in listed.text
    assert "accessToken" not in listed.text


async def test_callback_rejects_a_replayed_state(
    client: AsyncClient,
    db_session: AsyncSession,
    google: FakeCalendarProvider,
) -> None:
    user = await create_user(db_session)
    await sign_in(client, db_session, user)
    url = await start_oauth(client, provider=CalendarProviderName.GOOGLE)
    state = state_from_url(url)

    first = await client.get(
        "/api/v1/calendar-connections/callback/google",
        params={"code": "code", "state": state},
    )
    assert_response(first, 303)

    second = await client.get(
        "/api/v1/calendar-connections/callback/google",
        params={"code": "code", "state": state},
    )

    assert_response(second, 303)
    assert "calendar=error" in second.headers["location"]
    assert "reason=invalid_oauth_state" in second.headers["location"]
    connections = (await db_session.scalars(select(CalendarConnection))).all()
    assert len(connections) == 1


async def test_callback_rejects_an_expired_state(
    client: AsyncClient,
    db_session: AsyncSession,
    google: FakeCalendarProvider,
    clock,
) -> None:
    user = await create_user(db_session)
    await sign_in(client, db_session, user)
    state = state_from_url(await start_oauth(client, provider=CalendarProviderName.GOOGLE))
    clock.advance(minutes=11)

    response = await client.get(
        "/api/v1/calendar-connections/callback/google",
        params={"code": "code", "state": state},
    )

    assert_response(response, 303)
    assert "reason=invalid_oauth_state" in response.headers["location"]


async def test_callback_rejects_a_state_for_another_provider(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    user = await create_user(db_session)
    await sign_in(client, db_session, user)
    state = state_from_url(await start_oauth(client, provider=CalendarProviderName.GOOGLE))

    response = await client.get(
        "/api/v1/calendar-connections/callback/microsoft",
        params={"code": "code", "state": state},
    )

    assert_response(response, 303)
    assert "reason=invalid_oauth_state" in response.headers["location"]


async def test_callback_requires_the_originating_session(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    user = await create_user(db_session)
    await sign_in(client, db_session, user)
    state = state_from_url(await start_oauth(client, provider=CalendarProviderName.GOOGLE))
    client.cookies.clear()

    response = await client.get(
        "/api/v1/calendar-connections/callback/google",
        params={"code": "code", "state": state},
    )

    assert_response(response, 303)
    assert "reason=invalid_oauth_state" in response.headers["location"]


async def test_callback_maps_a_revoked_consent_to_an_error(
    client: AsyncClient,
    db_session: AsyncSession,
    google: FakeCalendarProvider,
) -> None:
    user = await create_user(db_session)
    await sign_in(client, db_session, user)
    state = state_from_url(await start_oauth(client, provider=CalendarProviderName.GOOGLE))
    google.exchange_error = CalendarProviderError(ProviderErrorKind.INVALID_GRANT)

    response = await client.get(
        "/api/v1/calendar-connections/callback/google",
        params={"code": "code", "state": state},
    )

    assert_response(response, 303)
    assert "reason=provider_error" in response.headers["location"]


async def test_disable_and_disconnect_revoke_the_token(
    client: AsyncClient,
    db_session: AsyncSession,
    google: FakeCalendarProvider,
) -> None:
    user = await create_user(db_session)
    await connect_through_callback(
        client,
        db_session,
        user,
        provider=CalendarProviderName.GOOGLE,
    )
    connection = await db_session.scalar(select(CalendarConnection))
    assert connection is not None

    disabled = await client.patch(
        f"/api/v1/users/me/calendar-connections/{connection.id}",
        json={"syncEnabled": False},
    )
    assert_response(disabled, 200)
    assert disabled.json()["syncEnabled"] is False

    deleted = await client.delete(f"/api/v1/users/me/calendar-connections/{connection.id}")
    assert_response(deleted, 204)

    assert google.revoked_tokens == [google.refresh_token]
    await db_session.refresh(connection)
    assert connection.status == CalendarConnectionStatus.REVOKED
    assert connection.access_token_enc is None
    assert connection.refresh_token_enc is None
    assert connection.sync_enabled is False

    again = await client.delete(f"/api/v1/users/me/calendar-connections/{connection.id}")
    assert_response(again, 204)


async def test_disconnect_can_delete_the_app_calendar(
    client: AsyncClient,
    db_session: AsyncSession,
    google: FakeCalendarProvider,
) -> None:
    user = await create_user(db_session)
    await connect_through_callback(
        client,
        db_session,
        user,
        provider=CalendarProviderName.GOOGLE,
    )
    connection = await db_session.scalar(select(CalendarConnection))
    assert connection is not None
    connection.external_calendar_id = google.calendar_id
    await db_session.flush()

    response = await client.delete(
        f"/api/v1/users/me/calendar-connections/{connection.id}",
        params={"deleteCalendar": "true"},
    )

    assert_response(response, 204)
    assert google.calls == ["delete_calendar", "revoke"]
    assert google.deleted_calendars == [google.calendar_id]
    await db_session.refresh(connection)
    assert connection.external_calendar_id is None


async def test_on_demand_sync_queues_a_job(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    user = await create_user(db_session)
    await connect_through_callback(
        client,
        db_session,
        user,
        provider=CalendarProviderName.GOOGLE,
    )
    connection = await db_session.scalar(select(CalendarConnection))
    assert connection is not None

    response = await client.post(
        "/api/v1/users/me/calendar-syncs",
        json={"connectionId": str(connection.id)},
    )

    assert_response(response, 202)
    assert response.json()["jobId"]
