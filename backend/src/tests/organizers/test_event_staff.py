from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.events.enums import EventStatus
from app.organizers.enums import EventRole
from app.organizers.models import EventStaff
from app.participation.enums import RegistrationStatus
from app.users.models import UserStatus
from tests.factories import (
    create_event,
    create_event_staff,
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
