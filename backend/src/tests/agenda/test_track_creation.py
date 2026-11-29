"""Creating tracks of an event (agenda builder lookup)."""

from uuid import UUID, uuid4

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.agenda.models import Track
from app.events.models import Event
from app.organizers.enums import OrganizerRole
from tests import factories
from tests.helpers import login
from tests.support import FrozenClock
from tests.utils import assert_response


async def create_owned_event(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> Event:
    user = await login(client, db_session, clock)
    organizer = await factories.create_organizer(db_session)
    await factories.create_membership(db_session, organizer, user, role=OrganizerRole.OWNER)
    return await factories.create_event(db_session, organizer=organizer, created_by=user)


async def test_owner_creates_a_track(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    event = await create_owned_event(client, db_session, clock)

    response = await client.post(
        f"/api/v1/events/{event.id}/tracks",
        json={"name": "Edge AI", "color": "#FF8800"},
    )

    assert_response(response, 201)
    body = response.json()
    assert set(body) == {"id", "name", "color"}
    assert body["name"] == "Edge AI"
    assert body["color"] == "#FF8800"

    track = await db_session.get(Track, UUID(body["id"]))
    assert track is not None
    assert track.event_id == event.id
    assert track.name == "Edge AI"


async def test_track_color_defaults_to_blue(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    event = await create_owned_event(client, db_session, clock)

    response = await client.post(
        f"/api/v1/events/{event.id}/tracks",
        json={"name": "Cloud"},
    )

    assert_response(response, 201)
    assert response.json()["color"] == "#3B82F6"


async def test_track_requires_management_permissions(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    event = await create_owned_event(client, db_session, clock)
    await login(client, db_session, clock)

    response = await client.post(
        f"/api/v1/events/{event.id}/tracks",
        json={"name": "Edge AI"},
    )

    assert_response(response, 403)
    assert response.json()["error"]["code"] == "organizer_access_denied"


async def test_track_validation_rejects_bad_color_and_blank_name(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    event = await create_owned_event(client, db_session, clock)

    bad_color = await client.post(
        f"/api/v1/events/{event.id}/tracks",
        json={"name": "Edge AI", "color": "orange"},
    )
    blank_name = await client.post(
        f"/api/v1/events/{event.id}/tracks",
        json={"name": "   "},
    )

    assert_response(bad_color, 422)
    assert_response(blank_name, 422)


async def test_track_name_over_column_limit_returns_422(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    """`tracks.name` is VARCHAR(100); a longer name must fail validation, not the DB."""
    event = await create_owned_event(client, db_session, clock)

    at_limit = await client.post(
        f"/api/v1/events/{event.id}/tracks",
        json={"name": "a" * 100},
    )
    too_long = await client.post(
        f"/api/v1/events/{event.id}/tracks",
        json={"name": "a" * 101},
    )

    assert_response(at_limit, 201)
    assert_response(too_long, 422)


async def test_create_track_requires_auth(client: AsyncClient) -> None:
    response = await client.post(
        f"/api/v1/events/{uuid4()}/tracks",
        json={"name": "Edge AI"},
    )

    assert_response(response, 401)
