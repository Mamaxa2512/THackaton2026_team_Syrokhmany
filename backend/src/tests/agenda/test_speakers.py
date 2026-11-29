"""CRUD for the global speaker reference catalog."""

from typing import Any
from uuid import uuid4

from httpx import AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agenda.enums import AgendaItemType
from app.agenda.models import SessionSpeaker, Speaker
from app.organizers.enums import OrganizerRole
from app.users.models import UserStatus
from tests import factories
from tests.helpers import login
from tests.support import FrozenClock
from tests.utils import assert_response


def speaker_payload(**overrides: Any) -> dict[str, Any]:
    values: dict[str, Any] = {
        "name": "Ada Lovelace",
        "bio": "Mathematician",
        "company": "Telekom",
        "links": {"website": "https://example.com/ada"},
    }
    values.update(overrides)
    return values


async def login_with_team(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
    role: OrganizerRole = OrganizerRole.OWNER,
) -> None:
    """Sign in a user who belongs to a team with `role`."""
    user = await login(client, db_session, clock)
    organizer = await factories.create_organizer(db_session)
    await factories.create_membership(db_session, organizer, user, role=role)


async def test_list_speakers_is_empty_then_sorted_and_paginated(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    await login(client, db_session, clock)

    empty = await client.get("/api/v1/speakers")
    assert_response(empty, 200)
    assert empty.json() == {"items": [], "total": 0, "limit": 20, "offset": 0}

    for name in ("Zulu", "Ada", "Mike"):
        await factories.create_speaker(db_session, name=name)

    response = await client.get("/api/v1/speakers", params={"limit": 2, "offset": 1})

    assert_response(response, 200)
    body = response.json()
    assert [speaker["name"] for speaker in body["items"]] == ["Mike", "Zulu"]
    assert body["total"] == 3
    assert body["limit"] == 2
    assert body["offset"] == 1


async def test_create_speaker_returns_created_resource_with_location(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    await login_with_team(client, db_session, clock)

    response = await client.post(
        "/api/v1/speakers",
        json=speaker_payload(
            name="  Ada   Lovelace ",
            bio="  First programmer  ",
            company=" Deutsche   Telekom ",
        ),
    )

    assert_response(response, 201)
    body = response.json()
    assert body["name"] == "Ada Lovelace"
    assert body["bio"] == "First programmer"
    assert body["company"] == "Deutsche Telekom"
    assert body["links"] == {"website": "https://example.com/ada"}
    assert set(body) == {"id", "name", "bio", "company", "links"}
    assert response.headers["location"] == f"/api/v1/speakers/{body['id']}"

    fetched = await client.get(f"/api/v1/speakers/{body['id']}")

    assert_response(fetched, 200)
    assert fetched.json() == body


async def test_create_speaker_with_only_a_name(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    await login_with_team(client, db_session, clock)

    response = await client.post("/api/v1/speakers", json={"name": "Grace Hopper"})

    assert_response(response, 201)
    body = response.json()
    assert body["name"] == "Grace Hopper"
    assert body["bio"] is None
    assert body["company"] is None
    assert body["links"] is None


async def test_speaker_mutations_require_auth(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    speaker = await factories.create_speaker(db_session)

    created = await client.post("/api/v1/speakers", json={"name": "Grace Hopper"})
    patched = await client.patch(f"/api/v1/speakers/{speaker.id}", json={"name": "Grace"})
    deleted = await client.delete(f"/api/v1/speakers/{speaker.id}")

    assert_response(created, 401)
    assert_response(patched, 401)
    assert_response(deleted, 401)


async def test_patch_updates_only_provided_fields_and_null_clears(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    await login_with_team(client, db_session, clock)
    speaker = await factories.create_speaker(
        db_session,
        name="Ada Lovelace",
        bio="Mathematician",
        company="Telekom",
        links={"website": "https://example.com/ada"},
    )

    updated = await client.patch(
        f"/api/v1/speakers/{speaker.id}",
        json={"company": "Deutsche Telekom"},
    )

    assert_response(updated, 200)
    body = updated.json()
    assert body["name"] == "Ada Lovelace"
    assert body["bio"] == "Mathematician"
    assert body["company"] == "Deutsche Telekom"
    assert body["links"] == {"website": "https://example.com/ada"}

    cleared = await client.patch(
        f"/api/v1/speakers/{speaker.id}",
        json={"bio": None, "links": None},
    )

    assert_response(cleared, 200)
    body = cleared.json()
    assert body["name"] == "Ada Lovelace"
    assert body["bio"] is None
    assert body["links"] is None
    assert body["company"] == "Deutsche Telekom"


async def test_patch_with_blank_name_returns_422(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    await login_with_team(client, db_session, clock)
    speaker = await factories.create_speaker(db_session)

    response = await client.patch(f"/api/v1/speakers/{speaker.id}", json={"name": "   "})

    assert_response(response, 422)


async def test_unknown_speaker_returns_404(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    await login_with_team(client, db_session, clock)
    missing_id = uuid4()

    fetched = await client.get(f"/api/v1/speakers/{missing_id}")
    patched = await client.patch(f"/api/v1/speakers/{missing_id}", json={"name": "Grace"})
    deleted = await client.delete(f"/api/v1/speakers/{missing_id}")

    for response in (fetched, patched, deleted):
        assert_response(response, 404)
        assert response.json()["error"]["code"] == "speaker_not_found"


async def test_delete_speaker_removes_its_session_links(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    await login_with_team(client, db_session, clock)
    event = await factories.create_event(db_session)
    speaker = await factories.create_speaker(db_session)
    item = await factories.create_agenda_item(
        db_session,
        event,
        type=AgendaItemType.SESSION,
    )
    session = await factories.create_session(db_session, item)
    await factories.attach_speaker(db_session, session, speaker)

    deleted = await client.delete(f"/api/v1/speakers/{speaker.id}")

    assert_response(deleted, 204)
    remaining = await db_session.scalar(
        select(func.count())
        .select_from(SessionSpeaker)
        .where(SessionSpeaker.speaker_id == speaker.id)
    )
    assert remaining == 0
    missing = await client.get(f"/api/v1/speakers/{speaker.id}")
    assert_response(missing, 404)
    assert missing.json()["error"]["code"] == "speaker_not_found"


async def test_inactive_user_cannot_create_update_or_delete(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    speaker = await factories.create_speaker(db_session)
    await login(client, db_session, clock, status=UserStatus.PENDING)

    created = await client.post("/api/v1/speakers", json={"name": "Grace Hopper"})
    patched = await client.patch(f"/api/v1/speakers/{speaker.id}", json={"name": "Grace"})
    deleted = await client.delete(f"/api/v1/speakers/{speaker.id}")

    for response in (created, patched, deleted):
        assert_response(response, 403)
        assert response.json()["error"]["code"] == "inactive_user"


async def test_user_without_a_team_cannot_mutate_the_catalog(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    speaker = await factories.create_speaker(db_session)
    await login(client, db_session, clock)

    created = await client.post("/api/v1/speakers", json={"name": "Grace Hopper"})
    patched = await client.patch(f"/api/v1/speakers/{speaker.id}", json={"name": "Grace"})
    deleted = await client.delete(f"/api/v1/speakers/{speaker.id}")

    for response in (created, patched, deleted):
        assert_response(response, 403)
        assert response.json()["error"]["code"] == "organizer_access_denied"

    assert (
        await db_session.scalar(
            select(func.count()).select_from(Speaker).where(Speaker.id == speaker.id)
        )
        == 1
    )


async def test_team_member_cannot_create_speakers(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    await login_with_team(client, db_session, clock, role=OrganizerRole.MEMBER)

    response = await client.post("/api/v1/speakers", json={"name": "Grace Hopper"})

    assert_response(response, 403)
    assert response.json()["error"]["code"] == "organizer_access_denied"


async def test_team_manager_can_create_speakers(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    await login_with_team(client, db_session, clock, role=OrganizerRole.MANAGER)

    response = await client.post("/api/v1/speakers", json={"name": "Grace Hopper"})

    assert_response(response, 201)
    assert response.json()["name"] == "Grace Hopper"


async def test_patch_with_null_name_returns_422_validation_error(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    await login_with_team(client, db_session, clock)
    speaker = await factories.create_speaker(db_session, name="Ada Lovelace")

    response = await client.patch(f"/api/v1/speakers/{speaker.id}", json={"name": None})

    assert_response(response, 422)
    body = response.json()
    assert set(body) == {"error"}
    assert body["error"]["code"] == "validation_error"
    assert "name" in body["error"]["message"]

    unchanged = await client.get(f"/api/v1/speakers/{speaker.id}")
    assert_response(unchanged, 200)
    assert unchanged.json()["name"] == "Ada Lovelace"


async def test_whitespace_only_optionals_become_null(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    await login_with_team(client, db_session, clock)
    speaker = await factories.create_speaker(
        db_session,
        name="Ada Lovelace",
        bio="Mathematician",
        company="Telekom",
    )

    created = await client.post(
        "/api/v1/speakers",
        json={"name": "Grace Hopper", "company": "   ", "bio": "   "},
    )
    patched = await client.patch(
        f"/api/v1/speakers/{speaker.id}",
        json={"company": "   ", "bio": "   "},
    )

    assert_response(created, 201)
    assert created.json()["company"] is None
    assert created.json()["bio"] is None

    assert_response(patched, 200)
    assert patched.json()["company"] is None
    assert patched.json()["bio"] is None

    await db_session.refresh(speaker)
    assert speaker.company is None
    assert speaker.bio is None

    fetched = await client.get(f"/api/v1/speakers/{speaker.id}")
    assert_response(fetched, 200)
    assert fetched.json()["company"] is None
    assert fetched.json()["bio"] is None


async def test_reads_need_a_session_but_not_a_team(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    speaker = await factories.create_speaker(db_session)

    anonymous_list = await client.get("/api/v1/speakers")
    anonymous_get = await client.get(f"/api/v1/speakers/{speaker.id}")
    for response in (anonymous_list, anonymous_get):
        assert_response(response, 401)
        assert response.json()["error"]["code"] == "unauthenticated"

    await login(client, db_session, clock)

    listed = await client.get("/api/v1/speakers")
    fetched = await client.get(f"/api/v1/speakers/{speaker.id}")

    assert_response(listed, 200)
    assert [item["id"] for item in listed.json()["items"]] == [str(speaker.id)]
    assert_response(fetched, 200)
    assert fetched.json()["id"] == str(speaker.id)
