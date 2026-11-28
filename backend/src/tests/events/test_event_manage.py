from uuid import uuid4

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.users.models import UserStatus
from tests.events.helpers import create_draft, event_payload
from tests.helpers import add_member, authenticate, create_team, login
from tests.support import FrozenClock
from tests.utils import assert_response


async def test_owner_creates_draft_event(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    await login(client, db_session, clock)
    team_id = await create_team(client)

    response = await client.post(
        f"/api/v1/organizers/{team_id}/events",
        json=event_payload(),
    )

    assert_response(response, 201)
    body = response.json()
    assert body["status"] == "DRAFT"
    assert body["slug"] == "telekom-ai-day"
    assert body["organizer"]["id"] == str(team_id)
    assert body["organizer"]["name"] == "Telekom Events"
    assert body["venue"] is None
    assert response.headers["location"] == (f"/api/v1/organizers/{team_id}/events/{body['id']}")


async def test_explicit_slug_is_kept(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    await login(client, db_session, clock)
    team_id = await create_team(client)

    body = await create_draft(client, team_id, slug="custom-ai-day")

    assert body["slug"] == "custom-ai-day"


async def test_explicit_slug_conflict_returns_409(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    await login(client, db_session, clock)
    team_id = await create_team(client)
    await create_draft(client, team_id, slug="same-slug")

    response = await client.post(
        f"/api/v1/organizers/{team_id}/events",
        json=event_payload(slug="same-slug"),
    )

    assert_response(response, 409)
    assert response.json()["error"]["code"] == "event_slug_conflict"


async def test_auto_slug_is_deduplicated(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    await login(client, db_session, clock)
    team_id = await create_team(client)

    first = await create_draft(client, team_id)
    second = await create_draft(client, team_id)

    assert first["slug"] == "telekom-ai-day"
    assert second["slug"] == "telekom-ai-day-2"


async def test_member_cannot_create_event(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    await login(client, db_session, clock)
    team_id = await create_team(client)
    member = await login(client, db_session, clock)
    await add_member(db_session, team_id, member)

    response = await client.post(
        f"/api/v1/organizers/{team_id}/events",
        json=event_payload(),
    )

    assert_response(response, 403)
    assert response.json()["error"]["code"] == "organizer_access_denied"


async def test_non_member_cannot_create_event(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    await login(client, db_session, clock)
    team_id = await create_team(client)
    await login(client, db_session, clock)

    response = await client.post(
        f"/api/v1/organizers/{team_id}/events",
        json=event_payload(),
    )

    assert_response(response, 403)
    assert response.json()["error"]["code"] == "organizer_access_denied"


async def test_unauthenticated_cannot_create_event(client: AsyncClient) -> None:
    response = await client.post(
        f"/api/v1/organizers/{uuid4()}/events",
        json=event_payload(),
    )

    assert_response(response, 401)


async def test_pending_user_cannot_create_event(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    await login(client, db_session, clock)
    team_id = await create_team(client)
    await login(client, db_session, clock, status=UserStatus.PENDING)

    response = await client.post(
        f"/api/v1/organizers/{team_id}/events",
        json=event_payload(),
    )

    assert_response(response, 403)
    assert response.json()["error"]["code"] == "inactive_user"


async def test_end_before_start_returns_422(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    await login(client, db_session, clock)
    team_id = await create_team(client)

    response = await client.post(
        f"/api/v1/organizers/{team_id}/events",
        json=event_payload(startAt="2026-05-01T18:00:00Z", endAt="2026-05-01T09:00:00Z"),
    )

    assert_response(response, 422)


async def test_invalid_timezone_returns_422(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    await login(client, db_session, clock)
    team_id = await create_team(client)

    response = await client.post(
        f"/api/v1/organizers/{team_id}/events",
        json=event_payload(timezone="Mars/Olympus"),
    )

    assert_response(response, 422)


async def test_unknown_venue_returns_422(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    await login(client, db_session, clock)
    team_id = await create_team(client)

    response = await client.post(
        f"/api/v1/organizers/{team_id}/events",
        json=event_payload(venueId=str(uuid4())),
    )

    assert_response(response, 422)
    assert response.json()["error"]["code"] == "unknown_venue"


async def test_member_reads_team_draft(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    await login(client, db_session, clock)
    team_id = await create_team(client)
    draft = await create_draft(client, team_id)
    member = await login(client, db_session, clock)
    await add_member(db_session, team_id, member)

    response = await client.get(f"/api/v1/organizers/{team_id}/events/{draft['id']}")

    assert_response(response, 200)
    assert response.json()["status"] == "DRAFT"


async def test_foreign_event_under_own_team_returns_404(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    first = await login(client, db_session, clock)
    first_team = await create_team(client, name="First Team")
    await login(client, db_session, clock)
    second_team = await create_team(client, name="Second Team")
    foreign = await create_draft(client, second_team)

    await authenticate(client, db_session, clock, first)
    response = await client.get(f"/api/v1/organizers/{first_team}/events/{foreign['id']}")

    assert_response(response, 404)
    assert response.json()["error"]["code"] == "event_not_found"


async def test_foreign_team_returns_403(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    first = await login(client, db_session, clock)
    await create_team(client, name="First Team")
    await login(client, db_session, clock)
    second_team = await create_team(client, name="Second Team")
    foreign = await create_draft(client, second_team)

    await authenticate(client, db_session, clock, first)
    response = await client.get(f"/api/v1/organizers/{second_team}/events/{foreign['id']}")

    assert_response(response, 403)
    assert response.json()["error"]["code"] == "organizer_access_denied"


async def test_event_can_reference_an_existing_venue(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    await login(client, db_session, clock)
    team_id = await create_team(client)

    venue_response = await client.post(
        "/api/v1/venues",
        json={"name": "Telekom Dome", "address": "Bonn"},
    )
    assert_response(venue_response, 201)
    venue = venue_response.json()

    draft = await create_draft(client, team_id, venueId=venue["id"])

    assert draft["venue"]["id"] == venue["id"]
    assert draft["venue"]["name"] == "Telekom Dome"
