"""Management of an event's on-site perks."""

from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.events.enums import EventStatus
from app.events.models import Event
from app.organizers.enums import EventRole, OrganizerRole
from app.users.models import User, UserStatus
from tests import factories
from tests.events.helpers import create_draft
from tests.helpers import add_member, create_team, login
from tests.support import FrozenClock
from tests.utils import assert_response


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


async def create_team_event(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> tuple[User, UUID, dict[str, Any]]:
    user = await login(client, db_session, clock)
    team_id = await create_team(client)
    event = await create_draft(client, team_id)
    return user, team_id, event


async def create_managed_event(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
    **overrides: Any,
) -> tuple[User, Event]:
    user = await login(client, db_session, clock)
    organizer = await factories.create_organizer(db_session)
    await factories.create_membership(db_session, organizer, user)
    event = await factories.create_event(
        db_session,
        organizer=organizer,
        created_by=user,
        **overrides,
    )
    return user, event


async def test_owner_creates_perk_with_defaults(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    _, _, event = await create_team_event(client, db_session, clock)

    response = await client.post(
        f"/api/v1/events/{event['id']}/perks",
        json=perk_payload(),
    )

    assert_response(response, 201)
    body = response.json()
    assert body["category"] == "MERCH"
    assert body["name"] == "Event T-shirt"
    assert body["description"] == "Cotton shirt"
    assert body["imageUrl"] == "https://example.com/shirt.png"
    assert body["sizes"] == ["S", "M"]
    assert body["note"] == "One per attendee"
    assert body["locationNote"] == "Desk 3"
    assert body["availableFrom"] is None
    assert body["availableUntil"] is None
    assert body["position"] == 0
    assert body["isActive"] is True
    assert "eventId" not in body
    assert "createdAt" not in body
    assert response.headers["location"] == (f"/api/v1/events/{event['id']}/perks/{body['id']}")

    defaults = await client.post(
        f"/api/v1/events/{event['id']}/perks",
        json={"category": "FOOD", "name": "Pretzel"},
    )
    assert_response(defaults, 201)
    created = defaults.json()
    assert created["position"] == 0
    assert created["isActive"] is True
    assert created["description"] is None
    assert created["sizes"] is None


async def test_manager_can_manage_perks(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    _, team_id, event = await create_team_event(client, db_session, clock)
    manager = await login(client, db_session, clock)
    await add_member(db_session, team_id, manager, role=OrganizerRole.MANAGER)

    created = await client.post(
        f"/api/v1/events/{event['id']}/perks",
        json=perk_payload(),
    )
    assert_response(created, 201)
    perk_id = created.json()["id"]

    fetched = await client.get(f"/api/v1/events/{event['id']}/perks/{perk_id}")
    assert_response(fetched, 200)
    assert fetched.json()["name"] == "Event T-shirt"

    updated = await client.patch(
        f"/api/v1/events/{event['id']}/perks/{perk_id}",
        json={"name": "Updated T-shirt"},
    )
    assert_response(updated, 200)
    assert updated.json()["name"] == "Updated T-shirt"

    deleted = await client.delete(f"/api/v1/events/{event['id']}/perks/{perk_id}")
    assert_response(deleted, 204)


async def test_member_cannot_manage_perks(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    _, team_id, event = await create_team_event(client, db_session, clock)
    member = await login(client, db_session, clock)
    await add_member(db_session, team_id, member, role=OrganizerRole.MEMBER)

    created = await client.post(
        f"/api/v1/events/{event['id']}/perks",
        json=perk_payload(),
    )
    assert_response(created, 403)
    assert created.json()["error"]["code"] == "organizer_access_denied"

    listed = await client.get(f"/api/v1/events/{event['id']}/perks")
    assert_response(listed, 403)
    assert listed.json()["error"]["code"] == "organizer_access_denied"


async def test_foreign_team_cannot_manage_perks(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    _, _, event = await create_team_event(client, db_session, clock)
    await login(client, db_session, clock)
    await create_team(client, name="Other Team")

    foreign = await client.get(f"/api/v1/events/{event['id']}/perks")

    assert_response(foreign, 403)
    assert foreign.json()["error"]["code"] == "organizer_access_denied"


async def test_unauthenticated_requests_return_401(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    _, _, event = await create_team_event(client, db_session, clock)
    client.cookies.clear()

    listed = await client.get(f"/api/v1/events/{event['id']}/perks")
    assert_response(listed, 401)

    created = await client.post(
        f"/api/v1/events/{event['id']}/perks",
        json=perk_payload(),
    )
    assert_response(created, 401)


async def test_inactive_user_cannot_manage_perks(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    _, _, event = await create_team_event(client, db_session, clock)
    await login(client, db_session, clock, status=UserStatus.PENDING)

    response = await client.post(
        f"/api/v1/events/{event['id']}/perks",
        json=perk_payload(),
    )

    assert_response(response, 403)
    assert response.json()["error"]["code"] == "inactive_user"


async def test_unknown_event_returns_404(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    await login(client, db_session, clock)

    response = await client.post(
        f"/api/v1/events/{uuid4()}/perks",
        json=perk_payload(),
    )

    assert_response(response, 404)
    assert response.json()["error"]["code"] == "event_not_found"


async def test_perk_of_another_event_is_not_found(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    user, event = await create_managed_event(client, db_session, clock)
    other_organizer = await factories.create_organizer(db_session)
    await factories.create_membership(db_session, other_organizer, user)
    other = await factories.create_event(
        db_session,
        organizer=other_organizer,
        created_by=user,
    )
    perk = await factories.create_perk(db_session, other)

    response = await client.get(f"/api/v1/events/{event.id}/perks/{perk.id}")

    assert_response(response, 404)
    assert response.json()["error"]["code"] == "perk_not_found"


async def test_list_includes_inactive_and_orders_by_position_then_created_at(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    _, event = await create_managed_event(client, db_session, clock)
    await factories.create_perk(
        db_session,
        event,
        name="Inactive first",
        position=0,
        is_active=False,
    )
    await factories.create_perk(
        db_session,
        event,
        name="Later same position",
        position=1,
        created_at=datetime(2026, 1, 2, tzinfo=UTC),
    )
    await factories.create_perk(
        db_session,
        event,
        name="Earlier same position",
        position=1,
        created_at=datetime(2026, 1, 1, tzinfo=UTC),
    )
    await factories.create_perk(db_session, event, name="Last", position=2)

    response = await client.get(f"/api/v1/events/{event.id}/perks")

    assert_response(response, 200)
    body = response.json()
    assert [perk["name"] for perk in body["items"]] == [
        "Inactive first",
        "Earlier same position",
        "Later same position",
        "Last",
    ]
    assert body["total"] == 4
    assert body["limit"] == 20
    assert body["offset"] == 0


async def test_patch_toggles_state_and_clears_nullable_fields(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    _, _, event = await create_team_event(client, db_session, clock)
    created = await client.post(
        f"/api/v1/events/{event['id']}/perks",
        json=perk_payload(
            availableFrom="2026-05-01T09:00:00Z",
            availableUntil="2026-05-01T18:00:00Z",
        ),
    )
    assert_response(created, 201)
    perk_id = created.json()["id"]

    response = await client.patch(
        f"/api/v1/events/{event['id']}/perks/{perk_id}",
        json={
            "isActive": False,
            "position": 7,
            "description": None,
            "imageUrl": None,
            "sizes": None,
            "note": None,
            "locationNote": None,
            "availableFrom": None,
            "availableUntil": None,
        },
    )

    assert_response(response, 200)
    body = response.json()
    assert body["isActive"] is False
    assert body["position"] == 7
    assert body["description"] is None
    assert body["imageUrl"] is None
    assert body["sizes"] is None
    assert body["note"] is None
    assert body["locationNote"] is None
    assert body["availableFrom"] is None
    assert body["availableUntil"] is None
    assert body["name"] == "Event T-shirt"


async def test_explicit_null_for_required_fields_returns_422(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    _, _, event = await create_team_event(client, db_session, clock)
    created = await client.post(
        f"/api/v1/events/{event['id']}/perks",
        json=perk_payload(),
    )
    assert_response(created, 201)
    perk_id = created.json()["id"]

    for field in ("category", "name", "position", "isActive"):
        response = await client.patch(
            f"/api/v1/events/{event['id']}/perks/{perk_id}",
            json={field: None},
        )

        assert_response(response, 422)


async def test_availability_window_is_validated_on_create(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    _, _, event = await create_team_event(client, db_session, clock)

    response = await client.post(
        f"/api/v1/events/{event['id']}/perks",
        json=perk_payload(
            availableFrom="2026-05-01T12:00:00Z",
            availableUntil="2026-05-01T11:00:00Z",
        ),
    )

    assert_response(response, 422)


async def test_availability_window_is_validated_against_existing_value_on_patch(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    _, _, event = await create_team_event(client, db_session, clock)
    created = await client.post(
        f"/api/v1/events/{event['id']}/perks",
        json=perk_payload(availableFrom="2026-05-01T12:00:00Z"),
    )
    assert_response(created, 201)
    perk_id = created.json()["id"]

    response = await client.patch(
        f"/api/v1/events/{event['id']}/perks/{perk_id}",
        json={"availableUntil": "2026-05-01T11:00:00Z"},
    )

    assert_response(response, 422)


async def test_delete_removes_the_perk(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    _, _, event = await create_team_event(client, db_session, clock)
    created = await client.post(
        f"/api/v1/events/{event['id']}/perks",
        json=perk_payload(),
    )
    assert_response(created, 201)
    perk_id = created.json()["id"]

    deleted = await client.delete(f"/api/v1/events/{event['id']}/perks/{perk_id}")
    assert_response(deleted, 204)

    fetched = await client.get(f"/api/v1/events/{event['id']}/perks/{perk_id}")
    assert_response(fetched, 404)
    assert fetched.json()["error"]["code"] == "perk_not_found"


async def test_cancelled_event_blocks_mutations_but_allows_reads(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    _, event = await create_managed_event(
        client,
        db_session,
        clock,
        status=EventStatus.CANCELLED,
    )
    perk = await factories.create_perk(db_session, event)

    listed = await client.get(f"/api/v1/events/{event.id}/perks")
    assert_response(listed, 200)
    assert [item["id"] for item in listed.json()["items"]] == [str(perk.id)]

    fetched = await client.get(f"/api/v1/events/{event.id}/perks/{perk.id}")
    assert_response(fetched, 200)

    created = await client.post(
        f"/api/v1/events/{event.id}/perks",
        json=perk_payload(),
    )
    assert_response(created, 409)
    assert created.json()["error"]["code"] == "event_cancelled"

    updated = await client.patch(
        f"/api/v1/events/{event.id}/perks/{perk.id}",
        json={"name": "Renamed"},
    )
    assert_response(updated, 409)
    assert updated.json()["error"]["code"] == "event_cancelled"

    deleted = await client.delete(f"/api/v1/events/{event.id}/perks/{perk.id}")
    assert_response(deleted, 409)
    assert deleted.json()["error"]["code"] == "event_cancelled"


async def test_event_staff_lead_without_team_role_is_forbidden(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    _, event = await create_managed_event(client, db_session, clock)
    lead = await login(client, db_session, clock)
    await factories.create_event_staff(db_session, event, lead, role=EventRole.LEAD)

    response = await client.get(f"/api/v1/events/{event.id}/perks")

    assert_response(response, 403)
    assert response.json()["error"]["code"] == "organizer_access_denied"
