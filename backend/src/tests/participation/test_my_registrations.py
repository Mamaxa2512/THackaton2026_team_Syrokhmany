from datetime import UTC, datetime, timedelta

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.participation.enums import RegistrationStatus
from tests.factories import create_event, create_registration, create_user
from tests.utils import assert_response, sign_in


async def test_my_registrations_lists_only_mine_with_events(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    user = await create_user(db_session, email="ada@example.com", name="Ada")
    other = await create_user(db_session, email="grace@example.com", name="Grace")
    first_event = await create_event(db_session, title="First")
    second_event = await create_event(db_session, title="Second")
    other_event = await create_event(db_session, title="Other")
    base = datetime(2026, 5, 1, tzinfo=UTC)
    await create_registration(db_session, first_event, user, created_at=base)
    await create_registration(
        db_session,
        second_event,
        user,
        created_at=base + timedelta(hours=1),
    )
    await create_registration(db_session, other_event, other)
    await sign_in(client, db_session, user)

    response = await client.get("/api/v1/users/me/registrations")

    assert_response(response, 200)
    body = response.json()
    assert body["total"] == 2
    assert [item["eventId"] for item in body["items"]] == [
        str(second_event.id),
        str(first_event.id),
    ]
    assert body["items"][0]["event"]["id"] == str(second_event.id)
    assert body["items"][0]["event"]["title"] == "Second"
    assert body["items"][0]["event"]["organizer"]["id"] == str(second_event.organizer_id)


async def test_my_registrations_is_empty_without_registrations(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    user = await create_user(db_session, email="ada@example.com")
    await sign_in(client, db_session, user)

    response = await client.get("/api/v1/users/me/registrations")

    assert_response(response, 200)
    assert response.json() == {"items": [], "total": 0, "limit": 20, "offset": 0}


async def test_my_registrations_includes_cancelled(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    user = await create_user(db_session, email="ada@example.com")
    event = await create_event(db_session)
    await create_registration(
        db_session,
        event,
        user,
        status=RegistrationStatus.CANCELLED,
    )
    await sign_in(client, db_session, user)

    response = await client.get("/api/v1/users/me/registrations")

    assert_response(response, 200)
    assert response.json()["items"][0]["status"] == RegistrationStatus.CANCELLED.value


async def test_my_registrations_paginate(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    user = await create_user(db_session, email="ada@example.com")
    events = [await create_event(db_session) for _ in range(3)]
    base = datetime(2026, 5, 1, tzinfo=UTC)
    for index, event in enumerate(events):
        await create_registration(
            db_session,
            event,
            user,
            created_at=base + timedelta(hours=index),
        )
    await sign_in(client, db_session, user)

    response = await client.get(
        "/api/v1/users/me/registrations",
        params={"limit": 1, "offset": 1},
    )

    assert_response(response, 200)
    body = response.json()
    assert body["total"] == 3
    assert body["limit"] == 1
    assert body["offset"] == 1
    assert [item["eventId"] for item in body["items"]] == [str(events[1].id)]


async def test_my_registrations_requires_authentication(
    client: AsyncClient,
) -> None:
    response = await client.get("/api/v1/users/me/registrations")

    assert_response(response, 401)
