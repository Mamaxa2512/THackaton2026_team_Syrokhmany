from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.organizers.enums import OrgStatus
from app.users.models import UserStatus
from tests.events.helpers import create_draft, publish
from tests.helpers import add_member, authenticate, create_team, login
from tests.support import FrozenClock
from tests.utils import assert_response


async def test_my_events_includes_drafts_and_member_teams(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    first = await login(client, db_session, clock)
    team_a = await create_team(client, name="Team A")
    draft_a = await create_draft(
        client,
        team_a,
        title="A draft",
        startAt="2026-05-01T09:00:00Z",
        endAt="2026-05-01T18:00:00Z",
    )
    published_a = await create_draft(
        client,
        team_a,
        title="A published",
        startAt="2026-06-01T09:00:00Z",
        endAt="2026-06-01T18:00:00Z",
    )
    await publish(client, published_a["id"])

    await login(client, db_session, clock)
    team_b = await create_team(client, name="Team B")
    event_b = await create_draft(
        client,
        team_b,
        title="B event",
        startAt="2026-07-01T09:00:00Z",
        endAt="2026-07-01T18:00:00Z",
    )
    team_c = await create_team(client, name="Team C")
    await create_draft(
        client,
        team_c,
        title="C event",
        startAt="2026-08-01T09:00:00Z",
        endAt="2026-08-01T18:00:00Z",
    )

    await add_member(db_session, team_b, first)
    await authenticate(client, db_session, clock, first)

    response = await client.get("/api/v1/users/me/events")

    assert_response(response, 200)
    body = response.json()
    assert [item["id"] for item in body["items"]] == [
        event_b["id"],
        published_a["id"],
        draft_a["id"],
    ]
    assert body["total"] == 3


async def test_my_events_filters_by_organizer(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    await login(client, db_session, clock)
    team_a = await create_team(client, name="Team A")
    draft_a = await create_draft(client, team_a, title="A event")
    team_b = await create_team(client, name="Team B")
    await create_draft(client, team_b, title="B event")

    response = await client.get(
        "/api/v1/users/me/events",
        params={"organizerId": str(team_a)},
    )

    assert_response(response, 200)
    assert [item["id"] for item in response.json()["items"]] == [draft_a["id"]]


async def test_my_events_excludes_suspended_organizers(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    first = await login(client, db_session, clock)
    team_a = await create_team(client, name="Team A")
    await create_draft(client, team_a, title="A event")

    await login(client, db_session, clock)
    team_b = await create_team(client, name="Team B")
    await create_draft(client, team_b, title="B event")
    organizer = await add_member(db_session, team_b, first)
    organizer.status = OrgStatus.SUSPENDED
    await db_session.flush()

    await authenticate(client, db_session, clock, first)
    response = await client.get("/api/v1/users/me/events")

    assert_response(response, 200)
    assert [item["title"] for item in response.json()["items"]] == ["A event"]


async def test_my_events_pagination_is_stable(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    await login(client, db_session, clock)
    team_id = await create_team(client)
    for day in (1, 2, 3):
        await create_draft(
            client,
            team_id,
            title=f"Event {day}",
            startAt=f"2026-05-0{day}T09:00:00Z",
            endAt=f"2026-05-0{day}T18:00:00Z",
        )

    full = await client.get("/api/v1/users/me/events", params={"limit": 100})
    assert_response(full, 200)
    expected = [item["id"] for item in full.json()["items"]]

    paged: list[str] = []
    for offset in (0, 2):
        response = await client.get(
            "/api/v1/users/me/events",
            params={"limit": 2, "offset": offset},
        )
        assert_response(response, 200)
        paged.extend(item["id"] for item in response.json()["items"])

    assert paged == expected


async def test_my_events_requires_auth(client: AsyncClient) -> None:
    response = await client.get("/api/v1/users/me/events")

    assert_response(response, 401)


async def test_my_events_rejects_pending_user(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    await login(client, db_session, clock, status=UserStatus.PENDING)

    response = await client.get("/api/v1/users/me/events")

    assert_response(response, 403)
    assert response.json()["error"]["code"] == "inactive_user"
