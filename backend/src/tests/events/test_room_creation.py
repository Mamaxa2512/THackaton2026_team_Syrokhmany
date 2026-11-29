"""Creating rooms of a venue (organizer agenda builder lookup)."""

from uuid import UUID, uuid4

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.events.models import Room
from app.users.models import UserStatus
from tests import factories
from tests.helpers import login
from tests.support import FrozenClock
from tests.utils import assert_response


async def test_active_user_creates_a_room(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    await login(client, db_session, clock)
    venue = await factories.create_venue(db_session)

    response = await client.post(
        f"/api/v1/venues/{venue.id}/rooms",
        json={
            "name": "Lab 3",
            "floor": "2",
            "capacity": 40,
            "mapX": 0.5,
            "mapY": 1.25,
        },
    )

    assert_response(response, 201)
    body = response.json()
    assert set(body) == {"id", "name", "floor", "capacity", "mapX", "mapY"}
    assert body["name"] == "Lab 3"
    assert body["floor"] == "2"
    assert body["capacity"] == 40
    assert body["mapX"] == 0.5
    assert body["mapY"] == 1.25

    room = await db_session.get(Room, UUID(body["id"]))
    assert room is not None
    assert room.venue_id == venue.id


async def test_room_optional_fields_default_to_null(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    await login(client, db_session, clock)
    venue = await factories.create_venue(db_session)

    response = await client.post(
        f"/api/v1/venues/{venue.id}/rooms",
        json={"name": "Lab 1"},
    )

    assert_response(response, 201)
    body = response.json()
    assert body["floor"] is None
    assert body["capacity"] is None
    assert body["mapX"] is None
    assert body["mapY"] is None


async def test_unknown_venue_returns_404(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    await login(client, db_session, clock)

    response = await client.post(
        f"/api/v1/venues/{uuid4()}/rooms",
        json={"name": "Lab 1"},
    )

    assert_response(response, 404)
    assert response.json()["error"]["code"] == "venue_not_found"


async def test_negative_capacity_returns_422(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    await login(client, db_session, clock)
    venue = await factories.create_venue(db_session)

    response = await client.post(
        f"/api/v1/venues/{venue.id}/rooms",
        json={"name": "Lab 1", "capacity": -1},
    )

    assert_response(response, 422)


async def test_create_room_requires_auth(client: AsyncClient) -> None:
    response = await client.post(
        f"/api/v1/venues/{uuid4()}/rooms",
        json={"name": "Lab 1"},
    )

    assert_response(response, 401)


async def test_pending_user_cannot_create_room(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    await login(client, db_session, clock, status=UserStatus.PENDING)
    venue = await factories.create_venue(db_session)

    response = await client.post(
        f"/api/v1/venues/{venue.id}/rooms",
        json={"name": "Lab 1"},
    )

    assert_response(response, 403)
    assert response.json()["error"]["code"] == "inactive_user"
