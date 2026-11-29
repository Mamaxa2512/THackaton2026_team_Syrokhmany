"""Contract, validation and end-to-end tests for the global speaker library.

``test_speakers.py`` covers the basic CRUD happy path. These tests pin down the
wire contract (exact keys, camelCase), input bounds, the ``links`` JSONB
round-trip, pagination invariants, the agenda/public-event wiring and the
authorization boundary between the global catalog and a single event's team.

The OpenAPI spec this app generates has no top-level ``tags`` array (FastAPI
only emits one when ``openapi_tags`` is configured), so the ``speakers`` tag is
asserted on the operations themselves.
"""

from typing import Any
from uuid import UUID

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agenda.enums import AgendaItemType, SessionStatus
from app.agenda.models import AgendaItem, Session, SessionSpeaker, Speaker
from app.events.models import Event
from app.organizers.enums import OrganizerRole, OrgStatus
from app.users.models import User
from tests import factories
from tests.helpers import login
from tests.support import FrozenClock
from tests.utils import assert_response

SPEAKER_KEYS = {"id", "name", "bio", "company", "links"}
LIST_KEYS = {"items", "total", "limit", "offset"}


def speaker_payload(**overrides: Any) -> dict[str, Any]:
    values: dict[str, Any] = {
        "name": "Ada Lovelace",
        "bio": "Mathematician and first programmer",
        "company": "Telekom",
        "links": {
            "profile": "https://example.com/ada",
            "mastodon": "https://social.example/@ada",
        },
    }
    values.update(overrides)
    return values


async def create_speaker_via_api(client: AsyncClient, **overrides: Any) -> dict[str, Any]:
    response = await client.post("/api/v1/speakers", json=speaker_payload(**overrides))
    assert_response(response, 201)
    body: dict[str, Any] = response.json()
    return body


async def managed_event(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> tuple[User, Event]:
    """Sign in a user who owns a fresh, published event."""
    user = await login(client, db_session, clock)
    organizer = await factories.create_organizer(db_session)
    await factories.create_membership(db_session, organizer, user, role=OrganizerRole.OWNER)
    event = await factories.create_event(
        db_session,
        organizer=organizer,
        created_by=user,
    )
    return user, event


async def login_with_team(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
    role: OrganizerRole = OrganizerRole.MANAGER,
    *,
    organizer_status: OrgStatus = OrgStatus.ACTIVE,
) -> User:
    """Sign in a user who belongs to a fresh team with `role`."""
    user = await login(client, db_session, clock)
    organizer = await factories.create_organizer(db_session, status=organizer_status)
    await factories.create_membership(db_session, organizer, user, role=role)
    return user


async def managed_session(
    db_session: AsyncSession,
    event: Event,
) -> tuple[AgendaItem, Session]:
    item = await factories.create_agenda_item(
        db_session,
        event,
        title="Deep dive",
        type=AgendaItemType.SESSION,
    )
    session = await factories.create_session(db_session, item, status=SessionStatus.SCHEDULED)
    return item, session


async def count_rows(db_session: AsyncSession, model: type[Any], **filters: Any) -> int:
    statement = select(func.count()).select_from(model)
    for column, value in filters.items():
        statement = statement.where(getattr(model, column) == value)
    return await db_session.scalar(statement) or 0


# ---------------------------------------------------------------------------
# 1. Response contract
# ---------------------------------------------------------------------------


async def test_speaker_payloads_expose_the_exact_wire_contract(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    await login_with_team(client, db_session, clock)

    created = await create_speaker_via_api(client)

    assert set(created) == SPEAKER_KEYS
    assert not any("_" in key for key in created)
    assert created["name"] == "Ada Lovelace"
    assert created["bio"] == "Mathematician and first programmer"
    assert created["company"] == "Telekom"
    assert created["links"] == {
        "profile": "https://example.com/ada",
        "mastodon": "https://social.example/@ada",
    }

    listed = await client.get("/api/v1/speakers")

    assert_response(listed, 200)
    body = listed.json()
    assert set(body) == LIST_KEYS
    assert (body["total"], body["limit"], body["offset"]) == (1, 20, 0)
    assert len(body["items"]) == 1
    assert set(body["items"][0]) == SPEAKER_KEYS
    assert body["items"][0] == created

    fetched = await client.get(f"/api/v1/speakers/{created['id']}")

    assert_response(fetched, 200)
    assert set(fetched.json()) == SPEAKER_KEYS
    assert fetched.json() == created


# ---------------------------------------------------------------------------
# 2. Validation
# ---------------------------------------------------------------------------


async def test_list_pagination_bounds_and_types_are_validated(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    await login(client, db_session, clock)

    rejected = (
        {"limit": 0},
        {"limit": 101},
        {"limit": -1},
        {"limit": "many"},
        {"offset": -1},
        {"offset": "first"},
    )
    for params in rejected:
        response = await client.get("/api/v1/speakers", params=params)
        assert_response(response, 422)
        assert response.json()["error"]["code"] == "validation_error", params

    for params in ({"limit": 1}, {"limit": 100}, {"offset": 0}, {}):
        assert_response(await client.get("/api/v1/speakers", params=params), 200)


async def test_create_speaker_field_limits_are_validated(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    await login_with_team(client, db_session, clock)

    rejected: dict[str, Any] = {
        "missing name": {},
        "empty name": {"name": ""},
        "blank name": {"name": "   "},
        "name over 200": {"name": "n" * 201},
        "bio over 10000": {"name": "Ada", "bio": "b" * 10001},
        "company over 200": {"name": "Ada", "company": "c" * 201},
        "links not a mapping": {"name": "Ada", "links": ["https://example.com"]},
    }
    for label, payload in rejected.items():
        response = await client.post("/api/v1/speakers", json=payload)
        assert_response(response, 422)
        assert response.json()["error"]["code"] == "validation_error", label

    boundary = await client.post(
        "/api/v1/speakers",
        json={"name": "n" * 200, "bio": "b" * 10000, "company": "c" * 200},
    )
    assert_response(boundary, 201)
    assert len(boundary.json()["name"]) == 200
    assert len(boundary.json()["bio"] or "") == 10000
    assert len(boundary.json()["company"] or "") == 200


async def test_patch_null_name_is_rejected_as_validation_error_and_keeps_the_row(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    await login(client, db_session, clock)
    speaker = await factories.create_speaker(
        db_session,
        name="Ada Lovelace",
        bio="Mathematician",
        company="Telekom",
    )

    response = await client.patch(f"/api/v1/speakers/{speaker.id}", json={"name": None})

    assert_response(response, 422)
    body = response.json()
    assert set(body) == {"error"}
    assert body["error"]["code"] == "validation_error"
    assert "name" in body["error"]["message"]

    unchanged = await client.get(f"/api/v1/speakers/{speaker.id}")
    assert_response(unchanged, 200)
    assert unchanged.json()["name"] == "Ada Lovelace"
    assert unchanged.json()["bio"] == "Mathematician"


async def test_patch_with_an_empty_body_is_a_noop(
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
    before = await client.get(f"/api/v1/speakers/{speaker.id}")
    assert_response(before, 200)

    patched = await client.patch(f"/api/v1/speakers/{speaker.id}", json={})

    assert_response(patched, 200)
    assert patched.json() == before.json()

    fetched = await client.get(f"/api/v1/speakers/{speaker.id}")
    assert_response(fetched, 200)
    assert fetched.json() == before.json()


# ---------------------------------------------------------------------------
# 3. `links` round-trip
# ---------------------------------------------------------------------------


async def test_links_round_trip_across_reads_and_can_be_replaced_then_cleared(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    await login_with_team(client, db_session, clock)
    links: dict[str, Any] = {
        "profile": "https://example.com/ada",
        "mastodon": "https://social.example/@ada",
        "meta": {"labels": ["math", "code"], "primary": True},
    }

    created = await create_speaker_via_api(client, links=links)
    assert created["links"] == links

    single = await client.get(f"/api/v1/speakers/{created['id']}")
    assert_response(single, 200)
    assert single.json()["links"] == links

    listed = await client.get("/api/v1/speakers")
    assert_response(listed, 200)
    assert [item["links"] for item in listed.json()["items"]] == [links]

    replacement = {"website": "https://ada.example", "mastodon": "@ada@social.example"}
    patched = await client.patch(
        f"/api/v1/speakers/{created['id']}",
        json={"links": replacement},
    )
    assert_response(patched, 200)
    assert patched.json()["links"] == replacement
    assert patched.json()["name"] == created["name"]
    assert patched.json()["bio"] == created["bio"]

    emptied = await client.patch(f"/api/v1/speakers/{created['id']}", json={"links": {}})
    assert_response(emptied, 200)
    assert emptied.json()["links"] == {}

    cleared = await client.patch(f"/api/v1/speakers/{created['id']}", json={"links": None})
    assert_response(cleared, 200)
    assert cleared.json()["links"] is None
    assert cleared.json()["company"] == created["company"]

    final = await client.get(f"/api/v1/speakers/{created['id']}")
    assert_response(final, 200)
    assert final.json()["links"] is None
    assert final.json()["name"] == created["name"]


# ---------------------------------------------------------------------------
# 4. Pagination and totals
# ---------------------------------------------------------------------------


async def test_pages_are_ordered_by_name_then_id_with_a_constant_total(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    await login(client, db_session, clock)
    names = ["Zoe", "Ada", "Ada", "Mike", "Bea", "Cem"]
    created = [await factories.create_speaker(db_session, name=name) for name in names]
    expected = [str(speaker.id) for speaker in sorted(created, key=lambda s: (s.name, s.id))]
    assert len(expected) == 6

    pages: dict[int, list[str]] = {}
    for offset in (0, 2, 4):
        response = await client.get(
            "/api/v1/speakers",
            params={"limit": 2, "offset": offset},
        )
        assert_response(response, 200)
        body = response.json()
        assert (body["limit"], body["offset"]) == (2, offset)
        assert body["total"] == 6
        pages[offset] = [item["id"] for item in body["items"]]
        assert pages[offset] == expected[offset : offset + 2], offset

    assert [speaker_id for offset in (0, 2, 4) for speaker_id in pages[offset]] == expected

    beyond = await client.get("/api/v1/speakers", params={"limit": 2, "offset": 10})
    assert_response(beyond, 200)
    assert beyond.json()["items"] == []
    assert beyond.json()["total"] == 6

    first = await client.get("/api/v1/speakers", params={"limit": 100})
    second = await client.get("/api/v1/speakers", params={"limit": 100})
    assert_response(first, 200)
    assert_response(second, 200)
    assert [item["id"] for item in first.json()["items"]] == expected
    assert [item["id"] for item in second.json()["items"]] == expected
    assert first.json()["total"] == second.json()["total"] == 6


# ---------------------------------------------------------------------------
# 5. End-to-end with the agenda and the public event page
# ---------------------------------------------------------------------------


async def test_speaker_created_through_the_api_is_published_then_removed(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    _, event = await managed_event(client, db_session, clock)
    item, _ = await managed_session(db_session, event)
    base = f"/api/v1/sessions/{item.id}/speakers"

    speaker = await create_speaker_via_api(client, name="Ada Lovelace", company="Telekom")

    attached = await client.put(f"{base}/{speaker['id']}", json={"role": "MODERATOR"})

    assert_response(attached, 201)
    assignment = attached.json()
    assert set(assignment) == {"speaker", "role"}
    assert assignment["speaker"] == speaker
    assert assignment["role"] == "MODERATOR"
    assert attached.headers["location"] == f"{base}/{speaker['id']}"

    listed = await client.get(base)
    assert_response(listed, 200)
    assert listed.json() == [assignment]

    public = await client.get(f"/api/v1/events/{event.slug}")
    assert_response(public, 200)
    public_agenda = public.json()["agenda"]
    assert [entry["id"] for entry in public_agenda] == [str(item.id)]
    assert public_agenda[0]["speakers"] == [assignment]

    deleted = await client.delete(f"/api/v1/speakers/{speaker['id']}")

    assert_response(deleted, 204)
    assert deleted.content == b""
    assert await count_rows(db_session, Speaker, id=speaker["id"]) == 0
    assert await count_rows(db_session, SessionSpeaker, speaker_id=speaker["id"]) == 0

    session_after = await client.get(base)
    assert_response(session_after, 200)
    assert session_after.json() == []

    public_after = await client.get(f"/api/v1/events/{event.slug}")
    assert_response(public_after, 200)
    agenda_after = public_after.json()["agenda"]
    assert [entry["id"] for entry in agenda_after] == [str(item.id)]
    assert agenda_after[0]["speakers"] == []

    # The session and its agenda item survive the speaker deletion.
    assert await count_rows(db_session, AgendaItem, id=item.id) == 1
    assert await count_rows(db_session, Session, agenda_item_id=item.id) == 1
    management = await client.get(f"/api/v1/events/{event.id}/agenda-items")
    assert_response(management, 200)
    assert management.json()["total"] == 1
    assert management.json()["items"][0]["speakers"] == []

    # A deleted speaker cannot be attached again, and deleting it twice is 404.
    reattach = await client.put(f"{base}/{speaker['id']}", json={"role": "SPEAKER"})
    assert_response(reattach, 404)
    assert reattach.json()["error"]["code"] == "speaker_not_found"

    second_delete = await client.delete(f"/api/v1/speakers/{speaker['id']}")
    assert_response(second_delete, 404)
    assert second_delete.json()["error"]["code"] == "speaker_not_found"


# ---------------------------------------------------------------------------
# 6. Authorization boundaries
# ---------------------------------------------------------------------------


async def test_every_speaker_route_requires_a_session_cookie(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    await login(client, db_session, clock)
    speaker = await factories.create_speaker(db_session)
    client.cookies.clear()

    attempts = {
        "list": await client.get("/api/v1/speakers"),
        "create": await client.post("/api/v1/speakers", json={"name": "Grace Hopper"}),
        "read": await client.get(f"/api/v1/speakers/{speaker.id}"),
        "patch": await client.patch(f"/api/v1/speakers/{speaker.id}", json={"name": "Grace"}),
        "delete": await client.delete(f"/api/v1/speakers/{speaker.id}"),
    }
    for label, response in attempts.items():
        assert_response(response, 401)
        body = response.json()
        assert set(body) == {"error"}, label
        assert body["error"]["code"] == "unauthenticated", label

    assert await count_rows(db_session, Speaker, id=speaker.id) == 1
    stored = await db_session.get(Speaker, speaker.id)
    assert stored is not None
    assert stored.name == "Ada Lovelace"


async def test_catalog_reads_are_global_but_writes_and_session_assignment_need_the_team(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    _, event = await managed_event(client, db_session, clock)
    item, _ = await managed_session(db_session, event)
    speaker = await factories.create_speaker(db_session, name="Outside Speaker")

    await login(client, db_session, clock)  # a user with no team and no membership

    # Reading the global catalog needs only an active session, no team.
    listed = await client.get("/api/v1/speakers")
    assert_response(listed, 200)
    assert [item_body["id"] for item_body in listed.json()["items"]] == [str(speaker.id)]
    assert_response(await client.get(f"/api/v1/speakers/{speaker.id}"), 200)

    # Writing the global catalog needs a management role in an active organizer.
    created = await client.post("/api/v1/speakers", json={"name": "Grace Hopper"})
    patched = await client.patch(
        f"/api/v1/speakers/{speaker.id}",
        json={"company": "Elsewhere"},
    )
    deleted = await client.delete(f"/api/v1/speakers/{speaker.id}")
    for response in (created, patched, deleted):
        assert_response(response, 403)
        assert response.json()["error"]["code"] == "organizer_access_denied"

    assert await count_rows(db_session, Speaker, id=speaker.id) == 1
    assert await count_rows(db_session, Speaker, name="Grace Hopper") == 0
    await db_session.refresh(speaker)
    assert speaker.company == "Telekom"

    # Session assignment still needs access to that single event's team.
    forbidden = await client.put(
        f"/api/v1/sessions/{item.id}/speakers/{speaker.id}",
        json={"role": "SPEAKER"},
    )
    assert_response(forbidden, 403)
    assert forbidden.json()["error"]["code"] == "organizer_access_denied"

    forbidden_list = await client.get(f"/api/v1/sessions/{item.id}/speakers")
    assert_response(forbidden_list, 403)
    assert forbidden_list.json()["error"]["code"] == "organizer_access_denied"


async def test_team_member_cannot_mutate_the_catalog(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    await login_with_team(client, db_session, clock, role=OrganizerRole.MEMBER)
    speaker = await factories.create_speaker(
        db_session,
        name="Ada Lovelace",
        company="Telekom",
    )

    created = await client.post("/api/v1/speakers", json={"name": "Grace Hopper"})
    patched = await client.patch(
        f"/api/v1/speakers/{speaker.id}",
        json={"company": "Elsewhere"},
    )
    deleted = await client.delete(f"/api/v1/speakers/{speaker.id}")

    for response in (created, patched, deleted):
        assert_response(response, 403)
        assert response.json()["error"]["code"] == "organizer_access_denied"

    assert await count_rows(db_session, Speaker, id=speaker.id) == 1
    assert await count_rows(db_session, Speaker, name="Grace Hopper") == 0
    await db_session.refresh(speaker)
    assert speaker.company == "Telekom"


async def test_active_membership_in_a_suspended_organizer_cannot_mutate_the_catalog(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    await login_with_team(
        client,
        db_session,
        clock,
        role=OrganizerRole.MANAGER,
        organizer_status=OrgStatus.SUSPENDED,
    )
    speaker = await factories.create_speaker(
        db_session,
        name="Ada Lovelace",
        company="Telekom",
    )

    created = await client.post("/api/v1/speakers", json={"name": "Grace Hopper"})
    patched = await client.patch(
        f"/api/v1/speakers/{speaker.id}",
        json={"company": "Elsewhere"},
    )
    deleted = await client.delete(f"/api/v1/speakers/{speaker.id}")

    for response in (created, patched, deleted):
        assert_response(response, 403)
        assert response.json()["error"]["code"] == "organizer_access_denied"

    assert await count_rows(db_session, Speaker, id=speaker.id) == 1
    assert await count_rows(db_session, Speaker, name="Grace Hopper") == 0
    await db_session.refresh(speaker)
    assert speaker.company == "Telekom"


@pytest.mark.parametrize("role", [OrganizerRole.MANAGER, OrganizerRole.ADMIN])
async def test_manager_and_admin_can_create_speakers(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
    role: OrganizerRole,
) -> None:
    await login_with_team(client, db_session, clock, role=role)

    response = await client.post("/api/v1/speakers", json={"name": "Grace Hopper"})

    assert_response(response, 201)
    body = response.json()
    assert body["name"] == "Grace Hopper"
    assert response.headers["location"] == f"/api/v1/speakers/{body['id']}"
    assert await count_rows(db_session, Speaker, id=UUID(body["id"])) == 1


async def test_whitespace_only_company_and_bio_persist_as_null(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    await login_with_team(client, db_session, clock)

    created = await client.post(
        "/api/v1/speakers",
        json={"name": "Grace Hopper", "company": "   ", "bio": "   "},
    )
    assert_response(created, 201)
    assert created.json()["company"] is None
    assert created.json()["bio"] is None
    stored = await db_session.get(Speaker, UUID(created.json()["id"]))
    assert stored is not None
    assert stored.company is None
    assert stored.bio is None

    speaker = await factories.create_speaker(
        db_session,
        name="Ada Lovelace",
        bio="Mathematician",
        company="Telekom",
    )

    company_cleared = await client.patch(
        f"/api/v1/speakers/{speaker.id}",
        json={"company": "   "},
    )
    assert_response(company_cleared, 200)
    assert company_cleared.json()["company"] is None
    assert company_cleared.json()["bio"] == "Mathematician"

    bio_cleared = await client.patch(
        f"/api/v1/speakers/{speaker.id}",
        json={"bio": "   "},
    )
    assert_response(bio_cleared, 200)
    assert bio_cleared.json()["company"] is None
    assert bio_cleared.json()["bio"] is None

    await db_session.refresh(speaker)
    assert speaker.company is None
    assert speaker.bio is None

    fetched = await client.get(f"/api/v1/speakers/{speaker.id}")
    assert_response(fetched, 200)
    assert fetched.json()["company"] is None
    assert fetched.json()["bio"] is None


# ---------------------------------------------------------------------------
# 7. OpenAPI
# ---------------------------------------------------------------------------


async def test_openapi_documents_the_speaker_library_without_a_route_collision(
    client: AsyncClient,
) -> None:
    spec = (await client.get("/openapi.json")).json()
    paths = spec["paths"]

    collection = paths["/api/v1/speakers"]
    single = paths["/api/v1/speakers/{speaker_id}"]
    assert {"get", "post"} <= set(collection)
    assert {"get", "patch", "delete"} <= set(single)

    for operation in (
        collection["get"],
        collection["post"],
        single["get"],
        single["patch"],
        single["delete"],
    ):
        assert operation["tags"] == ["speakers"]

    list_schema = collection["get"]["responses"]["200"]["content"]["application/json"]["schema"]
    assert list_schema["$ref"].endswith("/SpeakerList")
    assert single["get"]["responses"]["200"]["content"]["application/json"]["schema"][
        "$ref"
    ].endswith("/SpeakerRead")
    assert collection["post"]["responses"]["201"]["content"]["application/json"]["schema"][
        "$ref"
    ].endswith("/SpeakerRead")
    assert "204" in single["delete"]["responses"]

    parameters = {parameter["name"]: parameter for parameter in collection["get"]["parameters"]}
    assert set(parameters) == {"limit", "offset"}
    assert parameters["limit"]["schema"]["minimum"] == 1
    assert parameters["limit"]["schema"]["maximum"] == 100
    assert parameters["limit"]["schema"]["default"] == 20
    assert parameters["offset"]["schema"]["minimum"] == 0

    assert set(spec["components"]["schemas"]["SpeakerList"]["properties"]) == LIST_KEYS
    assert set(spec["components"]["schemas"]["SpeakerRead"]["properties"]) == SPEAKER_KEYS

    # `/api/v1/speakers` and the event-scoped `/sessions/{session_id}/speakers`
    # stay separate resources; the global path never takes a session id.
    session_speakers = paths["/api/v1/sessions/{session_id}/speakers"]
    assert "get" in session_speakers
    assert {"put", "delete"} <= set(paths["/api/v1/sessions/{session_id}/speakers/{speaker_id}"])
    assert not any(
        path.startswith("/api/v1/speakers/") and "{session_id}" in path for path in paths
    )
