from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.users.models import UserStatus
from tests.helpers import login
from tests.support import FrozenClock
from tests.utils import assert_response


async def test_list_venues_requires_auth(client: AsyncClient) -> None:
    response = await client.get("/api/v1/venues")

    assert_response(response, 401)


async def test_create_venue_requires_auth(client: AsyncClient) -> None:
    response = await client.post(
        "/api/v1/venues",
        json={"name": "Telekom Dome", "address": "Bonn"},
    )

    assert_response(response, 401)


async def test_create_and_list_venues(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    await login(client, db_session, clock)

    first = await client.post(
        "/api/v1/venues",
        json={"name": "Telekom Halle", "address": "Bonn"},
    )
    second = await client.post(
        "/api/v1/venues",
        json={"name": "Telekom Dome", "address": "Bonn"},
    )

    assert_response(first, 201)
    assert_response(second, 201)
    created = second.json()
    assert first.headers["location"] == f"/api/v1/venues/{first.json()['id']}"
    assert created["name"] == "Telekom Dome"
    assert created["address"] == "Bonn"

    response = await client.get("/api/v1/venues")

    assert_response(response, 200)
    body = response.json()
    assert [venue["name"] for venue in body["items"]] == [
        "Telekom Dome",
        "Telekom Halle",
    ]
    assert body["total"] == 2
    assert body["limit"] == 20
    assert body["offset"] == 0


async def test_duplicate_venue_returns_409(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    await login(client, db_session, clock)

    first = await client.post(
        "/api/v1/venues",
        json={"name": "Telekom Dome", "address": "Bonn"},
    )
    assert_response(first, 201)

    response = await client.post(
        "/api/v1/venues",
        json={"name": "Telekom Dome", "address": "Bonn"},
    )

    assert_response(response, 409)
    assert response.json()["error"]["code"] == "venue_conflict"


async def test_venue_fields_are_normalized(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    await login(client, db_session, clock)

    response = await client.post(
        "/api/v1/venues",
        json={"name": "  Telekom   Dome ", "address": " Friedrich-Ebert-Allee   140 "},
    )

    assert_response(response, 201)
    assert response.json()["name"] == "Telekom Dome"
    assert response.json()["address"] == "Friedrich-Ebert-Allee 140"


async def test_blank_venue_fields_return_422(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    await login(client, db_session, clock)

    response = await client.post(
        "/api/v1/venues",
        json={"name": "   ", "address": ""},
    )

    assert_response(response, 422)


async def test_venues_pagination_is_stable(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    await login(client, db_session, clock)
    for name in ("Alpha", "Beta", "Gamma"):
        response = await client.post(
            "/api/v1/venues",
            json={"name": name, "address": "Bonn"},
        )
        assert_response(response, 201)

    full = await client.get("/api/v1/venues", params={"limit": 100})
    assert_response(full, 200)
    expected = [venue["id"] for venue in full.json()["items"]]

    paged: list[str] = []
    for offset in (0, 2):
        response = await client.get(
            "/api/v1/venues",
            params={"limit": 2, "offset": offset},
        )
        assert_response(response, 200)
        paged.extend(venue["id"] for venue in response.json()["items"])

    assert paged == expected


async def test_pending_user_cannot_create_venue(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    await login(client, db_session, clock, status=UserStatus.PENDING)

    response = await client.post(
        "/api/v1/venues",
        json={"name": "Telekom Dome", "address": "Bonn"},
    )

    assert_response(response, 403)
    assert response.json()["error"]["code"] == "inactive_user"
