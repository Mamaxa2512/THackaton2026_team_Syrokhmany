"""Event staff roster, self check-in and single-event assignment (BACKEND_TODO 1.2)."""

from datetime import datetime, timedelta
from uuid import uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.events.models import Event
from app.organizers.enums import EventRole, OrganizerRole
from app.organizers.models import EventStaff, Organizer
from app.users.models import User
from tests import factories
from tests.helpers import authenticate
from tests.support import FrozenClock
from tests.utils import assert_response


def parse_instant(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


async def team_event(
    db_session: AsyncSession,
    *,
    role: OrganizerRole = OrganizerRole.OWNER,
) -> tuple[User, Organizer, Event]:
    """An event with one signed-out organizer member."""
    member = await factories.create_user(
        db_session,
        email=f"member-{uuid4().hex[:8]}@example.com",
        name="Team Member",
    )
    organizer = await factories.create_organizer(db_session)
    await factories.create_membership(db_session, organizer, member, role=role)
    event = await factories.create_event(
        db_session,
        organizer=organizer,
        created_by=member,
    )
    return member, organizer, event


async def test_roster_returns_people_labels_and_counts(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    owner, _, event = await team_event(db_session)
    lea = await factories.create_user(
        db_session,
        email="lea@telekom.com",
        name="Lea S.",
    )
    sam = await factories.create_user(
        db_session,
        email="sam@telekom.com",
        name="Sam T.",
    )
    await factories.create_event_staff(
        db_session,
        event,
        lea,
        role=EventRole.STAFF,
        role_label="Organizer",
        since=clock.now(),
    )
    await factories.create_event_staff(
        db_session,
        event,
        sam,
        role=EventRole.STAFF,
        role_label="Check-in Desk",
        since=clock.now() + timedelta(minutes=1),
        checked_in_at=clock.now(),
    )
    await authenticate(client, db_session, clock, owner)

    response = await client.get(f"/api/v1/events/{event.id}/staff")

    assert_response(response, 200)
    body = response.json()
    assert body["total"] == 2
    assert body["checkedInCount"] == 1
    assert [item["email"] for item in body["items"]] == ["lea@telekom.com", "sam@telekom.com"]
    first, second = body["items"]
    assert first["userId"] == str(lea.id)
    assert first["name"] == "Lea S."
    assert first["roleLabel"] == "Organizer"
    assert first["checkedInAt"] is None
    assert second["roleLabel"] == "Check-in Desk"
    assert parse_instant(second["checkedInAt"]) == clock.now()


async def test_event_staff_can_read_the_roster(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    _, _, event = await team_event(db_session)
    staff = await factories.create_user(
        db_session,
        email="staff@example.com",
        name="Staffer",
    )
    await factories.create_event_staff(db_session, event, staff, role=EventRole.STAFF)
    await authenticate(client, db_session, clock, staff)

    response = await client.get(f"/api/v1/events/{event.id}/staff")

    assert_response(response, 200)
    assert response.json()["items"][0]["name"] == "Staffer"


async def test_unrelated_user_cannot_read_the_roster(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    _, _, event = await team_event(db_session)
    outsider = await factories.create_user(
        db_session,
        email="outsider@example.com",
    )
    await authenticate(client, db_session, clock, outsider)

    response = await client.get(f"/api/v1/events/{event.id}/staff")

    assert_response(response, 403)
    assert response.json()["error"]["code"] == "event_access_denied"


async def test_roster_requires_authentication(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    _, _, event = await team_event(db_session)

    response = await client.get(f"/api/v1/events/{event.id}/staff")

    assert_response(response, 401)


@pytest.mark.parametrize(
    ("organizer_role", "event_role"),
    [
        (OrganizerRole.MEMBER, EventRole.STAFF),
        (OrganizerRole.MANAGER, EventRole.LEAD),
    ],
)
async def test_organizer_member_self_check_in_creates_the_row_once(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
    organizer_role: OrganizerRole,
    event_role: EventRole,
) -> None:
    member, organizer, event = await team_event(db_session, role=organizer_role)
    await authenticate(client, db_session, clock, member)
    arrived_at = clock.now()

    response = await client.put(f"/api/v1/events/{event.id}/staff/me/check-in")

    assert_response(response, 200)
    body = response.json()
    assert body["userId"] == str(member.id)
    assert body["name"] == "Team Member"
    assert body["email"] == member.email
    assert body["roleLabel"] == "Organizer"
    assert parse_instant(body["checkedInAt"]) == arrived_at
    staff = await db_session.scalar(
        select(EventStaff).where(
            EventStaff.event_id == event.id,
            EventStaff.user_id == member.id,
        )
    )
    assert staff is not None
    assert staff.role == event_role
    assert staff.since == arrived_at

    clock.advance(minutes=5)
    repeated = await client.put(f"/api/v1/events/{event.id}/staff/me/check-in")

    assert_response(repeated, 200)
    assert parse_instant(repeated.json()["checkedInAt"]) == arrived_at


async def test_self_check_out_clears_the_arrival_time(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    member, _, event = await team_event(db_session)
    await authenticate(client, db_session, clock, member)
    await client.put(f"/api/v1/events/{event.id}/staff/me/check-in")

    response = await client.delete(f"/api/v1/events/{event.id}/staff/me/check-in")

    assert_response(response, 204)
    staff = await db_session.scalar(
        select(EventStaff).where(
            EventStaff.event_id == event.id,
            EventStaff.user_id == member.id,
        )
    )
    assert staff is not None
    assert staff.checked_in_at is None

    repeated = await client.delete(f"/api/v1/events/{event.id}/staff/me/check-in")
    assert_response(repeated, 204)


async def test_assigned_staff_can_self_check_in(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    _, _, event = await team_event(db_session)
    staff = await factories.create_user(db_session, email="staff@example.com", name="Sam")
    await factories.create_event_staff(db_session, event, staff, role=EventRole.STAFF)
    await authenticate(client, db_session, clock, staff)
    arrived_at = clock.now()

    response = await client.put(f"/api/v1/events/{event.id}/staff/me/check-in")

    assert_response(response, 200)
    assert response.json()["name"] == "Sam"
    assert parse_instant(response.json()["checkedInAt"]) == arrived_at


async def test_unrelated_user_cannot_self_check_in(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    _, _, event = await team_event(db_session)
    outsider = await factories.create_user(db_session, email="outsider@example.com")
    await authenticate(client, db_session, clock, outsider)

    response = await client.put(f"/api/v1/events/{event.id}/staff/me/check-in")

    assert_response(response, 403)
    assert response.json()["error"]["code"] == "event_access_denied"


async def test_lead_assigns_updates_and_removes_staff(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    owner, _, event = await team_event(db_session)
    await authenticate(client, db_session, clock, owner)

    created = await client.post(
        f"/api/v1/events/{event.id}/staff",
        json={"email": "desk@example.com", "roleLabel": "Check-in Desk"},
    )

    assert_response(created, 201)
    body = created.json()
    user_id = body["userId"]
    assert body["eventId"] == str(event.id)
    assert body["email"] == "desk@example.com"
    assert body["name"] is None
    assert body["roleLabel"] == "Check-in Desk"
    assert body["checkedInAt"] is None
    assert created.headers["location"] == f"/api/v1/events/{event.id}/staff/{user_id}"

    duplicate = await client.post(
        f"/api/v1/events/{event.id}/staff",
        json={"email": "desk@example.com"},
    )

    assert_response(duplicate, 409)
    assert duplicate.json()["error"]["code"] == "event_staff_exists"

    checked_in_at = clock.now()
    checked_in = await client.patch(
        f"/api/v1/events/{event.id}/staff/{user_id}",
        json={"checkedIn": True},
    )

    assert_response(checked_in, 200)
    assert parse_instant(checked_in.json()["checkedInAt"]) == checked_in_at

    clock.advance(minutes=10)
    repeated = await client.patch(
        f"/api/v1/events/{event.id}/staff/{user_id}",
        json={"checkedIn": True},
    )

    assert_response(repeated, 200)
    assert parse_instant(repeated.json()["checkedInAt"]) == checked_in_at

    checked_out = await client.patch(
        f"/api/v1/events/{event.id}/staff/{user_id}",
        json={"checkedIn": False},
    )

    assert_response(checked_out, 200)
    assert checked_out.json()["checkedInAt"] is None

    relabelled = await client.patch(
        f"/api/v1/events/{event.id}/staff/{user_id}",
        json={"roleLabel": "Door"},
    )

    assert_response(relabelled, 200)
    assert relabelled.json()["roleLabel"] == "Door"

    empty_update = await client.patch(
        f"/api/v1/events/{event.id}/staff/{user_id}",
        json={},
    )
    assert_response(empty_update, 422)

    unknown = await client.patch(
        f"/api/v1/events/{event.id}/staff/{uuid4()}",
        json={"checkedIn": True},
    )

    assert_response(unknown, 404)
    assert unknown.json()["error"]["code"] == "event_staff_not_found"

    removed = await client.delete(f"/api/v1/events/{event.id}/staff/{user_id}")

    assert_response(removed, 204)
    repeated_remove = await client.delete(f"/api/v1/events/{event.id}/staff/{user_id}")
    assert_response(repeated_remove, 204)
    roster = await client.get(f"/api/v1/events/{event.id}/staff")
    assert roster.json()["total"] == 0


async def test_staff_role_cannot_manage_the_roster(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    owner, _, event = await team_event(db_session)
    staff = await factories.create_user(db_session, email="staff@example.com")
    await factories.create_event_staff(db_session, event, staff, role=EventRole.STAFF)
    await authenticate(client, db_session, clock, staff)

    created = await client.post(
        f"/api/v1/events/{event.id}/staff",
        json={"email": "another@example.com"},
    )
    changed = await client.patch(
        f"/api/v1/events/{event.id}/staff/{owner.id}",
        json={"checkedIn": True},
    )
    removed = await client.delete(f"/api/v1/events/{event.id}/staff/{owner.id}")

    assert_response(created, 403)
    assert_response(changed, 403)
    assert_response(removed, 403)


async def test_event_lead_can_manage_the_roster(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    _, _, event = await team_event(db_session)
    lead = await factories.create_user(db_session, email="lead@example.com")
    await factories.create_event_staff(db_session, event, lead, role=EventRole.LEAD)
    await authenticate(client, db_session, clock, lead)

    created = await client.post(
        f"/api/v1/events/{event.id}/staff",
        json={"email": "desk@example.com"},
    )
    assert_response(created, 201)
    user_id = created.json()["userId"]

    changed = await client.patch(
        f"/api/v1/events/{event.id}/staff/{user_id}",
        json={"checkedIn": True, "roleLabel": "Desk"},
    )
    assert_response(changed, 200)
    assert changed.json()["roleLabel"] == "Desk"

    removed = await client.delete(f"/api/v1/events/{event.id}/staff/{user_id}")
    assert_response(removed, 204)


async def test_staff_update_rejects_an_explicit_null_checked_in(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    owner, _, event = await team_event(db_session)
    await authenticate(client, db_session, clock, owner)
    created = await client.post(
        f"/api/v1/events/{event.id}/staff",
        json={"email": "desk@example.com"},
    )
    assert_response(created, 201)
    user_id = created.json()["userId"]

    response = await client.patch(
        f"/api/v1/events/{event.id}/staff/{user_id}",
        json={"checkedIn": None},
    )

    assert_response(response, 422)
    assert response.json()["error"]["code"] == "validation_error"


@pytest.mark.parametrize("role_label", ["", "   ", "\t\n"])
async def test_staff_update_rejects_a_blank_role_label(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
    role_label: str,
) -> None:
    owner, _, event = await team_event(db_session)
    await authenticate(client, db_session, clock, owner)
    created = await client.post(
        f"/api/v1/events/{event.id}/staff",
        json={"email": "desk@example.com"},
    )
    assert_response(created, 201)
    user_id = created.json()["userId"]

    response = await client.patch(
        f"/api/v1/events/{event.id}/staff/{user_id}",
        json={"roleLabel": role_label},
    )

    assert_response(response, 422)
    assert response.json()["error"]["code"] == "validation_error"
