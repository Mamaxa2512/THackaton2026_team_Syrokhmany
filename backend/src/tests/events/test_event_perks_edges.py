"""Edge cases and regressions for the event perk management API.

These tests are independent of ``test_event_perks.py``: they cover the
boundaries that the happy-path suite does not (cascade on event deletion,
open-ended availability windows, list replacement, pagination bounds,
ordering tie-breaks, cross-event scoping and the public read model).
"""

from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from httpx import AsyncClient, Response
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.events.enums import EventStatus
from app.events.models import Event, EventPerk
from app.organizers.enums import EventRole, OrganizerRole
from app.organizers.models import Organizer
from app.users.models import User
from tests import factories
from tests.helpers import login
from tests.support import FrozenClock
from tests.utils import assert_response

PERK_FIELDS = {
    "id",
    "category",
    "name",
    "description",
    "imageUrl",
    "sizes",
    "note",
    "locationNote",
    "availableFrom",
    "availableUntil",
    "position",
    "isActive",
}


def perk_payload(**overrides: Any) -> dict[str, Any]:
    values: dict[str, Any] = {
        "category": "MERCH",
        "name": "Event T-shirt",
        "description": "Cotton shirt",
        "imageUrl": "https://example.com/shirt.png",
        "sizes": ["S", "M"],
        "note": "One per attendee",
        "locationNote": "Desk 3",
        "position": 0,
        "isActive": True,
    }
    values.update(overrides)
    return values


def assert_error(response: Response, status_code: int, code: str) -> None:
    assert_response(response, status_code)
    assert response.json()["error"]["code"] == code


async def managed_event(
    client: AsyncClient,
    session: AsyncSession,
    clock: FrozenClock,
    *,
    role: OrganizerRole = OrganizerRole.OWNER,
    **overrides: Any,
) -> tuple[User, Organizer, Event]:
    """Sign in a user, give them a team role and create an event for the team."""
    user = await login(client, session, clock)
    organizer = await factories.create_organizer(session)
    await factories.create_membership(session, organizer, user, role=role)
    event = await factories.create_event(
        session,
        organizer=organizer,
        created_by=user,
        **overrides,
    )
    return user, organizer, event


async def add_perk(
    client: AsyncClient,
    event_id: UUID,
    **overrides: Any,
) -> dict[str, Any]:
    response = await client.post(
        f"/api/v1/events/{event_id}/perks",
        json=perk_payload(**overrides),
    )
    assert_response(response, 201)
    return response.json()


async def test_deleting_draft_event_cascades_perks_and_hides_endpoints(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    _, _, event = await managed_event(
        client,
        db_session,
        clock,
        status=EventStatus.DRAFT,
    )
    perk = await factories.create_perk(db_session, event, name="Cascaded")
    event_id = event.id
    perk_id = perk.id

    deleted = await client.delete(f"/api/v1/events/{event_id}")
    assert_response(deleted, 204)

    remaining = await db_session.scalar(
        select(func.count()).select_from(EventPerk).where(EventPerk.event_id == event_id)
    )
    assert remaining == 0

    endpoints = [
        await client.get(f"/api/v1/events/{event_id}/perks"),
        await client.get(f"/api/v1/events/{event_id}/perks/{perk_id}"),
        await client.patch(
            f"/api/v1/events/{event_id}/perks/{perk_id}",
            json={"name": "Renamed"},
        ),
        await client.delete(f"/api/v1/events/{event_id}/perks/{perk_id}"),
        await client.post(f"/api/v1/events/{event_id}/perks", json=perk_payload()),
    ]

    for response in endpoints:
        assert_error(response, 404, "event_not_found")


async def test_unknown_event_hides_every_perk_endpoint(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    await login(client, db_session, clock)
    event_id = uuid4()
    perk_id = uuid4()

    endpoints = [
        await client.get(f"/api/v1/events/{event_id}/perks"),
        await client.get(f"/api/v1/events/{event_id}/perks/{perk_id}"),
        await client.patch(
            f"/api/v1/events/{event_id}/perks/{perk_id}",
            json={"name": "Renamed"},
        ),
        await client.delete(f"/api/v1/events/{event_id}/perks/{perk_id}"),
        await client.post(f"/api/v1/events/{event_id}/perks", json=perk_payload()),
    ]

    for response in endpoints:
        assert_error(response, 404, "event_not_found")


async def test_create_accepts_open_ended_availability_windows(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    _, _, event = await managed_event(client, db_session, clock)

    from_only = await add_perk(
        client,
        event.id,
        availableFrom="2026-05-01T09:00:00Z",
    )
    assert from_only["availableFrom"].startswith("2026-05-01T09:00:00")
    assert from_only["availableUntil"] is None

    until_only = await add_perk(
        client,
        event.id,
        availableUntil="2026-05-01T18:00:00Z",
    )
    assert until_only["availableFrom"] is None
    assert until_only["availableUntil"].startswith("2026-05-01T18:00:00")


async def test_equal_availability_timestamps_are_rejected(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    _, _, event = await managed_event(client, db_session, clock)

    equal = await client.post(
        f"/api/v1/events/{event.id}/perks",
        json=perk_payload(
            availableFrom="2026-05-01T12:00:00Z",
            availableUntil="2026-05-01T12:00:00Z",
        ),
    )
    assert_response(equal, 422)

    perk = await add_perk(client, event.id, availableFrom="2026-05-01T12:00:00Z")

    # The existing `availableFrom` makes an equal `availableUntil` invalid.
    patch_until = await client.patch(
        f"/api/v1/events/{event.id}/perks/{perk['id']}",
        json={"availableUntil": "2026-05-01T12:00:00Z"},
    )
    assert_response(patch_until, 422)

    # Both sides set to the same instant in one PATCH is invalid too.
    patch_both = await client.patch(
        f"/api/v1/events/{event.id}/perks/{perk['id']}",
        json={
            "availableFrom": "2026-05-01T15:00:00Z",
            "availableUntil": "2026-05-01T15:00:00Z",
        },
    )
    assert_response(patch_both, 422)

    unchanged = await client.get(f"/api/v1/events/{event.id}/perks/{perk['id']}")
    assert_response(unchanged, 200)
    assert unchanged.json()["availableFrom"].startswith("2026-05-01T12:00:00")
    assert unchanged.json()["availableUntil"] is None


async def test_patch_can_clear_one_side_of_the_availability_window(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    _, _, event = await managed_event(client, db_session, clock)
    perk = await add_perk(
        client,
        event.id,
        availableFrom="2026-05-01T09:00:00Z",
        availableUntil="2026-05-01T18:00:00Z",
    )

    cleared_from = await client.patch(
        f"/api/v1/events/{event.id}/perks/{perk['id']}",
        json={"availableFrom": None},
    )
    assert_response(cleared_from, 200)
    assert cleared_from.json()["availableFrom"] is None
    assert cleared_from.json()["availableUntil"].startswith("2026-05-01T18:00:00")

    cleared_until = await client.patch(
        f"/api/v1/events/{event.id}/perks/{perk['id']}",
        json={"availableUntil": None},
    )
    assert_response(cleared_until, 200)
    assert cleared_until.json()["availableFrom"] is None
    assert cleared_until.json()["availableUntil"] is None

    reopened = await client.patch(
        f"/api/v1/events/{event.id}/perks/{perk['id']}",
        json={"availableFrom": "2026-05-02T09:00:00Z"},
    )
    assert_response(reopened, 200)
    assert reopened.json()["availableFrom"].startswith("2026-05-02T09:00:00")
    assert reopened.json()["availableUntil"] is None


async def test_patch_replaces_sizes_without_touching_other_perks(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    _, _, event = await managed_event(client, db_session, clock)
    first = await add_perk(client, event.id, sizes=["S", "M"])
    second = await add_perk(client, event.id, name="Hoodie", sizes=["S", "M"])

    patched = await client.patch(
        f"/api/v1/events/{event.id}/perks/{first['id']}",
        json={"sizes": ["L"]},
    )
    assert_response(patched, 200)
    assert patched.json()["sizes"] == ["L"]

    fetched = await client.get(f"/api/v1/events/{event.id}/perks/{first['id']}")
    assert_response(fetched, 200)
    assert fetched.json()["sizes"] == ["L"]

    sibling = await client.get(f"/api/v1/events/{event.id}/perks/{second['id']}")
    assert_response(sibling, 200)
    assert sibling.json()["sizes"] == ["S", "M"]

    # A later partial update must not reset or append to the replaced list.
    renamed = await client.patch(
        f"/api/v1/events/{event.id}/perks/{first['id']}",
        json={"name": "Renamed"},
    )
    assert_response(renamed, 200)
    assert renamed.json()["sizes"] == ["L"]


async def test_sizes_round_trips_empty_and_duplicate_values(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    _, _, event = await managed_event(client, db_session, clock)

    duplicates = await add_perk(client, event.id, sizes=["S", "S"])
    assert duplicates["sizes"] == ["S", "S"]

    emptied = await client.patch(
        f"/api/v1/events/{event.id}/perks/{duplicates['id']}",
        json={"sizes": []},
    )
    assert_response(emptied, 200)
    assert emptied.json()["sizes"] == []

    fetched = await client.get(f"/api/v1/events/{event.id}/perks/{duplicates['id']}")
    assert_response(fetched, 200)
    assert fetched.json()["sizes"] == []

    invalid = await client.patch(
        f"/api/v1/events/{event.id}/perks/{duplicates['id']}",
        json={"sizes": "S,M"},
    )
    assert_response(invalid, 422)


async def test_pagination_is_stable_and_bounds_are_validated(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    _, _, event = await managed_event(client, db_session, clock)
    for index in range(5):
        await factories.create_perk(
            db_session,
            event,
            name=f"Perk {index}",
            position=index,
            created_at=datetime(2026, 1, 1, 0, index, tzinfo=UTC),
        )

    for offset, expected in (
        (0, ["Perk 0", "Perk 1"]),
        (2, ["Perk 2", "Perk 3"]),
        (4, ["Perk 4"]),
        (5, []),
        (99, []),
    ):
        response = await client.get(f"/api/v1/events/{event.id}/perks?limit=2&offset={offset}")
        assert_response(response, 200)
        body = response.json()
        assert [item["name"] for item in body["items"]] == expected
        assert body["total"] == 5
        assert body["limit"] == 2
        assert body["offset"] == offset

    boundary = await client.get(f"/api/v1/events/{event.id}/perks?limit=100")
    assert_response(boundary, 200)
    assert len(boundary.json()["items"]) == 5

    for query in ("limit=0", "limit=101", "limit=-1", "offset=-1"):
        response = await client.get(f"/api/v1/events/{event.id}/perks?{query}")
        assert_response(response, 422)


async def test_equal_position_falls_back_to_created_at_then_id(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    _, _, event = await managed_event(client, db_session, clock)
    earlier = datetime(2026, 1, 1, tzinfo=UTC)
    later = datetime(2026, 1, 2, tzinfo=UTC)

    await factories.create_perk(
        db_session,
        event,
        name="Position wins",
        position=3,
        created_at=later,
        id=UUID(int=99),
    )
    await factories.create_perk(
        db_session,
        event,
        name="Earlier createdAt",
        position=4,
        created_at=earlier,
        id=UUID(int=50),
    )
    await factories.create_perk(
        db_session,
        event,
        name="Later, lower id",
        position=4,
        created_at=later,
        id=UUID(int=10),
    )
    await factories.create_perk(
        db_session,
        event,
        name="Later, higher id",
        position=4,
        created_at=later,
        id=UUID(int=90),
    )

    response = await client.get(f"/api/v1/events/{event.id}/perks")

    assert_response(response, 200)
    assert [item["name"] for item in response.json()["items"]] == [
        "Position wins",
        "Earlier createdAt",
        "Later, lower id",
        "Later, higher id",
    ]


async def test_perk_is_scoped_to_its_own_event(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    user, organizer, event_a = await managed_event(client, db_session, clock)
    event_b = await factories.create_event(
        db_session,
        organizer=organizer,
        created_by=user,
        slug="perk-scope-event-b",
    )
    perk = await factories.create_perk(db_session, event_a, name="Only on A")

    fetched = await client.get(f"/api/v1/events/{event_b.id}/perks/{perk.id}")
    assert_error(fetched, 404, "perk_not_found")

    patched = await client.patch(
        f"/api/v1/events/{event_b.id}/perks/{perk.id}",
        json={"name": "Hijacked"},
    )
    assert_error(patched, 404, "perk_not_found")

    deleted = await client.delete(f"/api/v1/events/{event_b.id}/perks/{perk.id}")
    assert_error(deleted, 404, "perk_not_found")

    listed = await client.get(f"/api/v1/events/{event_b.id}/perks")
    assert_response(listed, 200)
    assert listed.json()["items"] == []

    still_there = await client.get(f"/api/v1/events/{event_a.id}/perks/{perk.id}")
    assert_response(still_there, 200)
    assert still_there.json()["name"] == "Only on A"


async def test_manager_of_owning_team_manages_perks(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    _, _, event = await managed_event(
        client,
        db_session,
        clock,
        role=OrganizerRole.MANAGER,
    )

    created = await add_perk(client, event.id)
    fetched = await client.get(f"/api/v1/events/{event.id}/perks/{created['id']}")
    assert_response(fetched, 200)

    patched = await client.patch(
        f"/api/v1/events/{event.id}/perks/{created['id']}",
        json={"position": 2},
    )
    assert_response(patched, 200)
    assert patched.json()["position"] == 2

    listed = await client.get(f"/api/v1/events/{event.id}/perks")
    assert_response(listed, 200)
    assert [item["id"] for item in listed.json()["items"]] == [created["id"]]

    deleted = await client.delete(f"/api/v1/events/{event.id}/perks/{created['id']}")
    assert_response(deleted, 204)


async def test_manager_of_foreign_team_is_forbidden(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    _, _, event = await managed_event(client, db_session, clock)
    perk = await factories.create_perk(db_session, event, name="Original")

    foreign_user = await login(client, db_session, clock)
    foreign_team = await factories.create_organizer(db_session, name="Foreign Team")
    await factories.create_membership(
        db_session,
        foreign_team,
        foreign_user,
        role=OrganizerRole.MANAGER,
    )

    responses = [
        await client.get(f"/api/v1/events/{event.id}/perks"),
        await client.get(f"/api/v1/events/{event.id}/perks/{perk.id}"),
        await client.post(
            f"/api/v1/events/{event.id}/perks",
            json=perk_payload(),
        ),
        await client.patch(
            f"/api/v1/events/{event.id}/perks/{perk.id}",
            json={"name": "Hijacked"},
        ),
        await client.delete(f"/api/v1/events/{event.id}/perks/{perk.id}"),
    ]

    for response in responses:
        assert_error(response, 403, "organizer_access_denied")

    stored = await db_session.scalar(select(EventPerk.name).where(EventPerk.id == perk.id))
    assert stored == "Original"


async def test_event_staff_lead_cannot_mutate_perks(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    _, _, event = await managed_event(client, db_session, clock)
    perk = await factories.create_perk(db_session, event, name="Original")

    lead = await login(client, db_session, clock)
    await factories.create_event_staff(db_session, event, lead, role=EventRole.LEAD)

    responses = [
        await client.post(
            f"/api/v1/events/{event.id}/perks",
            json=perk_payload(),
        ),
        await client.patch(
            f"/api/v1/events/{event.id}/perks/{perk.id}",
            json={"name": "Hijacked"},
        ),
        await client.delete(f"/api/v1/events/{event.id}/perks/{perk.id}"),
    ]

    for response in responses:
        assert_error(response, 403, "organizer_access_denied")

    stored = await db_session.scalar(select(EventPerk.name).where(EventPerk.id == perk.id))
    assert stored == "Original"


async def test_public_detail_reflects_activation_and_hides_drafts(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    user, organizer, event = await managed_event(
        client,
        db_session,
        clock,
        slug="perks-public-edge",
    )
    created = await add_perk(
        client,
        event.id,
        availableFrom="2026-05-01T09:00:00Z",
        availableUntil="2026-05-01T18:00:00Z",
    )

    public = await client.get(f"/api/v1/events/{event.slug}")
    assert_response(public, 200)
    public_perks = public.json()["perks"]
    assert [item["id"] for item in public_perks] == [created["id"]]
    assert public_perks[0]["locationNote"] == "Desk 3"
    assert public_perks[0]["isActive"] is True

    hidden = await client.patch(
        f"/api/v1/events/{event.id}/perks/{created['id']}",
        json={"isActive": False},
    )
    assert_response(hidden, 200)

    public_after = await client.get(f"/api/v1/events/{event.slug}")
    assert_response(public_after, 200)
    assert [item["id"] for item in public_after.json()["perks"]] == []

    draft = await factories.create_event(
        db_session,
        organizer=organizer,
        created_by=user,
        slug="perks-draft-edge",
        status=EventStatus.DRAFT,
    )
    await factories.create_perk(db_session, draft, name="Draft perk")

    draft_detail = await client.get(f"/api/v1/events/{draft.slug}")
    assert_error(draft_detail, 404, "not_found")


async def test_create_location_and_camel_case_shape(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    _, _, event = await managed_event(client, db_session, clock)

    response = await client.post(
        f"/api/v1/events/{event.id}/perks",
        json=perk_payload(
            availableFrom="2026-05-01T09:00:00Z",
            availableUntil="2026-05-01T18:00:00Z",
        ),
    )

    assert_response(response, 201)
    body = response.json()
    assert response.headers["location"] == (f"/api/v1/events/{event.id}/perks/{body['id']}")
    assert response.headers["location"].startswith("/api/v1/events/")
    assert set(body) == PERK_FIELDS
    assert all("_" not in key for key in body)

    fetched = await client.get(response.headers["location"])
    assert_response(fetched, 200)
    assert fetched.json() == body

    listed = await client.get(f"/api/v1/events/{event.id}/perks")
    assert_response(listed, 200)
    assert set(listed.json()["items"][0]) == PERK_FIELDS

    patched = await client.patch(
        f"/api/v1/events/{event.id}/perks/{body['id']}",
        json={"note": None},
    )
    assert_response(patched, 200)
    assert set(patched.json()) == PERK_FIELDS


async def test_empty_and_invalid_payloads_are_handled(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    _, _, event = await managed_event(client, db_session, clock)
    perk = await add_perk(client, event.id)

    for payload in (
        {},
        {"category": "MERCH"},
        {"category": "MERCH", "name": "   "},
        perk_payload(position=-1),
    ):
        response = await client.post(
            f"/api/v1/events/{event.id}/perks",
            json=payload,
        )
        assert_response(response, 422)

    invalid_patch = await client.patch(
        f"/api/v1/events/{event.id}/perks/{perk['id']}",
        json={"position": -1},
    )
    assert_response(invalid_patch, 422)

    # An empty PATCH is a no-op, not a reset of the nullable fields.
    untouched = await client.patch(
        f"/api/v1/events/{event.id}/perks/{perk['id']}",
        json={},
    )
    assert_response(untouched, 200)
    assert untouched.json() == perk
