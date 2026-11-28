from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from tests.events.helpers import create_draft, publish
from tests.helpers import add_member, create_team, login
from tests.support import FrozenClock
from tests.utils import assert_response


async def test_publish_draft_makes_it_public(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    await login(client, db_session, clock)
    team_id = await create_team(client)
    draft = await create_draft(client, team_id)

    body = await publish(client, draft["id"])

    assert body["status"] == "PUBLISHED"
    catalog = await client.get("/api/v1/events")
    assert_response(catalog, 200)
    assert [item["slug"] for item in catalog.json()["items"]] == [draft["slug"]]
    detail = await client.get(f"/api/v1/events/{draft['slug']}")
    assert_response(detail, 200)


async def test_publish_ended_event_returns_409(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    await login(client, db_session, clock)
    team_id = await create_team(client)
    draft = await create_draft(
        client,
        team_id,
        startAt="2025-05-01T09:00:00Z",
        endAt="2025-05-01T18:00:00Z",
    )

    response = await client.patch(
        f"/api/v1/events/{draft['id']}",
        json={"visibility": "PUBLIC", "status": "PUBLISHED"},
    )

    assert_response(response, 409)
    assert response.json()["error"]["code"] == "event_already_ended"


async def test_publish_private_event_returns_409(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    await login(client, db_session, clock)
    team_id = await create_team(client)
    draft = await create_draft(client, team_id, visibility="PRIVATE")

    response = await client.patch(
        f"/api/v1/events/{draft['id']}",
        json={"status": "PUBLISHED"},
    )

    assert_response(response, 409)
    assert response.json()["error"]["code"] == "event_private_visibility"


async def test_published_event_cannot_return_to_draft(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    await login(client, db_session, clock)
    team_id = await create_team(client)
    draft = await create_draft(client, team_id)
    await publish(client, draft["id"])

    response = await client.patch(
        f"/api/v1/events/{draft['id']}",
        json={"status": "DRAFT"},
    )

    assert_response(response, 409)
    assert response.json()["error"]["code"] == "event_status_transition"


async def test_cancel_published_event(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    await login(client, db_session, clock)
    team_id = await create_team(client)
    draft = await create_draft(client, team_id)
    await publish(client, draft["id"])

    response = await client.patch(
        f"/api/v1/events/{draft['id']}",
        json={"status": "CANCELLED"},
    )

    assert_response(response, 200)
    assert response.json()["status"] == "CANCELLED"

    catalog = await client.get("/api/v1/events")
    assert_response(catalog, 200)
    assert catalog.json()["items"] == []
    detail = await client.get(f"/api/v1/events/{draft['slug']}")
    assert_response(detail, 404)


async def test_cancelled_event_is_read_only(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    await login(client, db_session, clock)
    team_id = await create_team(client)
    draft = await create_draft(client, team_id)
    await publish(client, draft["id"])
    response = await client.patch(
        f"/api/v1/events/{draft['id']}",
        json={"status": "CANCELLED"},
    )
    assert_response(response, 200)

    response = await client.patch(
        f"/api/v1/events/{draft['id']}",
        json={"title": "Still trying"},
    )

    assert_response(response, 409)
    assert response.json()["error"]["code"] == "event_cancelled"


async def test_slug_can_change_in_draft(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    await login(client, db_session, clock)
    team_id = await create_team(client)
    draft = await create_draft(client, team_id)

    response = await client.patch(
        f"/api/v1/events/{draft['id']}",
        json={"slug": "renamed-draft"},
    )

    assert_response(response, 200)
    assert response.json()["slug"] == "renamed-draft"


async def test_slug_is_locked_after_publish(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    await login(client, db_session, clock)
    team_id = await create_team(client)
    draft = await create_draft(client, team_id)
    await publish(client, draft["id"])

    response = await client.patch(
        f"/api/v1/events/{draft['id']}",
        json={"slug": "renamed-published"},
    )

    assert_response(response, 409)
    assert response.json()["error"]["code"] == "event_slug_locked"


async def test_published_event_stays_editable(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    await login(client, db_session, clock)
    team_id = await create_team(client)
    draft = await create_draft(client, team_id)
    await publish(client, draft["id"])

    response = await client.patch(
        f"/api/v1/events/{draft['id']}",
        json={"title": "Telekom AI Day — updated"},
    )

    assert_response(response, 200)
    assert response.json()["title"] == "Telekom AI Day — updated"


async def test_patch_end_before_start_returns_422(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    await login(client, db_session, clock)
    team_id = await create_team(client)
    draft = await create_draft(client, team_id)

    response = await client.patch(
        f"/api/v1/events/{draft['id']}",
        json={"endAt": "2026-05-01T08:00:00Z"},
    )

    assert_response(response, 422)


async def test_published_event_cannot_become_private(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    await login(client, db_session, clock)
    team_id = await create_team(client)
    draft = await create_draft(client, team_id)
    await publish(client, draft["id"])

    response = await client.patch(
        f"/api/v1/events/{draft['id']}",
        json={"visibility": "PRIVATE"},
    )

    assert_response(response, 409)
    assert response.json()["error"]["code"] == "event_private_visibility"


async def test_delete_draft(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    await login(client, db_session, clock)
    team_id = await create_team(client)
    draft = await create_draft(client, team_id)

    response = await client.delete(f"/api/v1/events/{draft['id']}")
    assert_response(response, 204)

    response = await client.get(f"/api/v1/organizers/{team_id}/events/{draft['id']}")
    assert_response(response, 404)


async def test_delete_published_event_returns_409(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    await login(client, db_session, clock)
    team_id = await create_team(client)
    draft = await create_draft(client, team_id)
    await publish(client, draft["id"])

    response = await client.delete(f"/api/v1/events/{draft['id']}")

    assert_response(response, 409)
    assert response.json()["error"]["code"] == "event_not_deletable"


async def test_member_cannot_patch_event(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    await login(client, db_session, clock)
    team_id = await create_team(client)
    draft = await create_draft(client, team_id)
    member = await login(client, db_session, clock)
    await add_member(db_session, team_id, member)

    response = await client.patch(
        f"/api/v1/events/{draft['id']}",
        json={"title": "Member edit"},
    )

    assert_response(response, 403)
    assert response.json()["error"]["code"] == "organizer_access_denied"


async def test_foreign_team_cannot_patch_event(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    await login(client, db_session, clock)
    team_id = await create_team(client)
    draft = await create_draft(client, team_id)
    await login(client, db_session, clock)

    response = await client.patch(
        f"/api/v1/events/{draft['id']}",
        json={"title": "Other team edit"},
    )

    assert_response(response, 403)
