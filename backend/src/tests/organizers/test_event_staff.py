from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.events.enums import EventStatus
from app.organizers.enums import EventRole, OrganizerRole
from app.organizers.models import EventStaff
from app.participation.enums import RegistrationStatus
from app.users.models import UserStatus
from tests.factories import (
    create_event,
    create_event_staff,
    create_membership,
    create_organizer,
    create_registration,
    create_user,
)
from tests.support import FrozenClock
from tests.utils import assert_response, sign_in


@pytest.mark.parametrize("role", [EventRole.LEAD, EventRole.STAFF])
async def test_event_staff_sees_attendees_of_their_event(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
    role: EventRole,
) -> None:
    staff = await create_user(db_session, email="staff@example.com", name="Sam")
    attendee = await create_user(db_session, email="attendee@example.com", name="Ada")
    event = await create_event(db_session, title="Demo Conference")
    await create_registration(db_session, event, attendee)
    await create_event_staff(db_session, event, staff, role=role)
    await sign_in(client, db_session, staff, now=clock.now())

    response = await client.get(f"/api/v1/events/{event.id}/registrations")

    assert_response(response, 200)
    body = response.json()
    assert body["total"] == 1
    item = body["items"][0]
    assert item["userId"] == str(attendee.id)
    assert item["name"] == "Ada"
    assert item["status"] == RegistrationStatus.CONFIRMED.value


async def test_event_staff_cannot_see_another_event(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    staff = await create_user(db_session, email="staff@example.com")
    own_event = await create_event(db_session)
    other_event = await create_event(db_session)
    await create_event_staff(db_session, own_event, staff, role=EventRole.LEAD)
    await sign_in(client, db_session, staff, now=clock.now())

    response = await client.get(f"/api/v1/events/{other_event.id}/registrations")

    assert_response(response, 403)
    assert response.json()["error"]["code"] == "event_access_denied"


async def test_non_staff_cannot_see_attendees(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    user = await create_user(db_session, email="guest@example.com")
    event = await create_event(db_session)
    await sign_in(client, db_session, user, now=clock.now())

    response = await client.get(f"/api/v1/events/{event.id}/registrations")

    assert_response(response, 403)


async def test_inactive_event_staff_is_forbidden(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    staff = await create_user(db_session, email="staff@example.com", status=UserStatus.PENDING)
    event = await create_event(db_session)
    await create_event_staff(db_session, event, staff, role=EventRole.LEAD)
    await sign_in(client, db_session, staff, now=clock.now())

    response = await client.get(f"/api/v1/events/{event.id}/registrations")

    assert_response(response, 403)


async def test_volunteer_and_speaker_cannot_see_attendees(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    event = await create_event(db_session)
    for role in (EventRole.VOLUNTEER, EventRole.SPEAKER):
        staff = await create_user(db_session, email=f"{role.value.lower()}@example.com")
        await create_event_staff(db_session, event, staff, role=role)
        await sign_in(
            client,
            db_session,
            staff,
            token=f"token-{role.value.lower()}",
            now=clock.now(),
        )

        response = await client.get(f"/api/v1/events/{event.id}/registrations")

        assert_response(response, 403)


async def test_attendee_list_requires_authentication(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    event = await create_event(db_session)

    response = await client.get(f"/api/v1/events/{event.id}/registrations")

    assert_response(response, 401)


async def test_attendee_list_hides_cancelled_registrations(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    staff = await create_user(db_session, email="staff@example.com")
    active = await create_user(db_session, email="active@example.com", name="Active")
    cancelled = await create_user(db_session, email="cancelled@example.com", name="Cancelled")
    event = await create_event(db_session)
    await create_registration(db_session, event, active)
    await create_registration(
        db_session,
        event,
        cancelled,
        status=RegistrationStatus.CANCELLED,
    )
    await create_event_staff(db_session, event, staff, role=EventRole.STAFF)
    await sign_in(client, db_session, staff, now=clock.now())

    response = await client.get(f"/api/v1/events/{event.id}/registrations")

    assert_response(response, 200)
    body = response.json()
    assert body["total"] == 1
    assert [item["userId"] for item in body["items"]] == [str(active.id)]


async def test_attendee_list_is_paginated_in_creation_order(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    staff = await create_user(db_session, email="staff@example.com")
    event = await create_event(db_session)
    base = datetime(2026, 5, 1, tzinfo=UTC)
    attendee_ids = []
    for index in range(3):
        attendee = await create_user(
            db_session,
            email=f"attendee-{index}@example.com",
        )
        attendee_ids.append(attendee.id)
        await create_registration(
            db_session,
            event,
            attendee,
            created_at=base + timedelta(hours=index),
        )
    await create_event_staff(db_session, event, staff, role=EventRole.STAFF)
    await sign_in(client, db_session, staff, now=clock.now())

    response = await client.get(
        f"/api/v1/events/{event.id}/registrations",
        params={"limit": 1, "offset": 1},
    )

    assert_response(response, 200)
    body = response.json()
    assert body["total"] == 3
    assert [item["userId"] for item in body["items"]] == [str(attendee_ids[1])]

    out_of_range = await client.get(
        f"/api/v1/events/{event.id}/registrations",
        params={"limit": 101},
    )
    assert_response(out_of_range, 422)


async def test_deleting_an_event_removes_its_staff(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    creator = await create_user(db_session, email="owner@example.com")
    staff = await create_user(db_session, email="staff@example.com")
    event = await create_event(
        db_session,
        status=EventStatus.DRAFT,
        created_by=creator,
    )
    await create_event_staff(db_session, event, staff)
    await sign_in(client, db_session, creator, now=clock.now())

    response = await client.delete(f"/api/v1/events/{event.id}")

    assert_response(response, 204)
    remaining = await db_session.scalar(select(EventStaff).where(EventStaff.event_id == event.id))
    assert remaining is None


async def test_manager_can_assign_manage_and_remove_event_staff(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    owner = await create_user(db_session, email="owner@example.com")
    staff = await create_user(db_session, email="staff@example.com", name="Sam")
    event = await create_event(db_session, created_by=owner)
    await sign_in(client, db_session, owner, now=clock.now())

    assigned = await client.post(
        f"/api/v1/events/{event.id}/staff",
        json={
            "email": staff.email,
            "role": EventRole.STAFF.value,
            "roleLabel": "Front desk",
        },
    )

    assert_response(assigned, 201)
    assert assigned.headers["location"].endswith(f"/staff/{staff.id}")
    assert assigned.json()["email"] == staff.email
    assert assigned.json()["roleLabel"] == "Front desk"

    updated = await client.patch(
        f"/api/v1/events/{event.id}/staff/{staff.id}",
        json={"checkedIn": True},
    )

    assert_response(updated, 200)
    assert updated.json()["checkedInAt"].replace("Z", "+00:00") == clock.now().isoformat()

    roster = await client.get(f"/api/v1/events/{event.id}/staff")

    assert_response(roster, 200)
    assert roster.json()["total"] == 1
    assert roster.json()["checkedInCount"] == 1
    assert roster.json()["items"][0]["name"] == "Sam"

    removed = await client.delete(f"/api/v1/events/{event.id}/staff/{staff.id}")

    assert_response(removed, 204)
    roster_after_removal = await client.get(f"/api/v1/events/{event.id}/staff")
    assert_response(roster_after_removal, 200)
    assert roster_after_removal.json()["total"] == 0


async def test_organizer_member_can_check_in_without_creating_on_checkout(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    owner = await create_user(db_session, email="owner@example.com")
    member = await create_user(db_session, email="member@example.com")
    organizer = await create_organizer(db_session)
    event = await create_event(db_session, organizer=organizer, created_by=owner)
    await create_membership(db_session, organizer, owner, role=OrganizerRole.OWNER)
    await create_membership(
        db_session,
        organizer,
        member,
        role=OrganizerRole.MEMBER,
    )
    await sign_in(client, db_session, member, now=clock.now())

    checkout_without_record = await client.delete(f"/api/v1/events/{event.id}/staff/me/check-in")

    assert_response(checkout_without_record, 204)
    empty_roster = await client.get(f"/api/v1/events/{event.id}/staff")
    assert_response(empty_roster, 200)
    assert empty_roster.json()["total"] == 0

    checked_in = await client.put(f"/api/v1/events/{event.id}/staff/me/check-in")

    assert_response(checked_in, 200)
    assert checked_in.json()["userId"] == str(member.id)
    assert checked_in.json()["roleLabel"] == "Organizer team"
    assert checked_in.json()["checkedInAt"].replace("Z", "+00:00") == clock.now().isoformat()

    checkout = await client.delete(f"/api/v1/events/{event.id}/staff/me/check-in")

    assert_response(checkout, 204)
    roster = await client.get(f"/api/v1/events/{event.id}/staff")
    assert_response(roster, 200)
    assert roster.json()["checkedInCount"] == 0


async def test_assigned_speaker_can_manage_only_their_own_presence(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    speaker = await create_user(db_session, email="speaker@example.com")
    event = await create_event(db_session)
    await create_event_staff(db_session, event, speaker, role=EventRole.SPEAKER)
    await sign_in(client, db_session, speaker, now=clock.now())

    checked_in = await client.put(f"/api/v1/events/{event.id}/staff/me/check-in")

    assert_response(checked_in, 200)
    assert checked_in.json()["userId"] == str(speaker.id)
    assert checked_in.json()["checkedInAt"].replace("Z", "+00:00") == clock.now().isoformat()

    forbidden_update = await client.patch(
        f"/api/v1/events/{event.id}/staff/{speaker.id}",
        json={"checkedIn": False},
    )
    assert_response(forbidden_update, 403)

    checkout = await client.delete(f"/api/v1/events/{event.id}/staff/me/check-in")
    assert_response(checkout, 204)
