from datetime import UTC, datetime
from uuid import uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.organizers.enums import EventRole
from app.organizers.models import Organizer
from app.participation.enums import RegistrationStatus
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


@pytest.fixture
def clock() -> FrozenClock:
    return FrozenClock(datetime(2026, 11, 29, 12, tzinfo=UTC))


async def test_event_staff_checks_in_registration_by_pass_code(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    staff = await create_user(db_session, email="staff@example.com")
    attendee = await create_user(db_session, email="attendee@example.com", name="Ada")
    event = await create_event(db_session)
    registration = await create_registration(db_session, event, attendee)
    await create_event_staff(db_session, event, staff, role=EventRole.STAFF)
    await sign_in(client, db_session, staff, now=clock.now())

    response = await client.post(
        f"/api/v1/events/{event.id}/check-in",
        json={"passCode": registration.id.hex},
    )

    assert_response(response, 200)
    body = response.json()
    assert body["record"]["registrationId"] == str(registration.id)
    assert body["record"]["passCode"] == registration.id.hex
    assert body["record"]["email"] == attendee.email
    assert body["record"]["status"] == RegistrationStatus.ATTENDED.value
    assert body["alreadyCheckedIn"] is False
    checked_in_at = body["record"]["checkedInAt"]

    clock.advance(minutes=1)
    repeated = await client.post(
        f"/api/v1/events/{event.id}/check-in",
        json={"registrationId": str(registration.id)},
    )

    assert_response(repeated, 200)
    assert repeated.json()["alreadyCheckedIn"] is True
    assert repeated.json()["record"]["checkedInAt"] == checked_in_at


async def test_organizer_member_can_check_in_and_undo_an_attendee(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    owner = await create_user(db_session, email="owner@example.com")
    organizer: Organizer = await create_organizer(db_session)
    await create_membership(db_session, organizer, owner)
    attendee = await create_user(db_session, email="attendee@example.com")
    event = await create_event(db_session, organizer=organizer, created_by=owner)
    registration = await create_registration(db_session, event, attendee)
    await sign_in(client, db_session, owner, now=clock.now())

    check_in = await client.post(
        f"/api/v1/events/{event.id}/check-in",
        json={"registrationId": str(registration.id)},
    )
    assert_response(check_in, 200)
    assert check_in.json()["alreadyCheckedIn"] is False

    undo = await client.delete(
        f"/api/v1/events/{event.id}/registrations/{registration.id}/check-in",
    )
    assert_response(undo, 204)
    assert registration.status == RegistrationStatus.CONFIRMED
    assert registration.checked_in_at is None


async def test_check_in_hides_registrations_from_other_events(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    staff = await create_user(db_session, email="staff@example.com")
    attendee = await create_user(db_session, email="attendee@example.com")
    event = await create_event(db_session)
    another_event = await create_event(db_session)
    registration = await create_registration(db_session, another_event, attendee)
    await create_event_staff(db_session, event, staff, role=EventRole.LEAD)
    await sign_in(client, db_session, staff, now=clock.now())

    response = await client.post(
        f"/api/v1/events/{event.id}/check-in",
        json={"registrationId": str(registration.id)},
    )

    assert_response(response, 404)


async def test_check_in_requires_event_access_and_a_registration_selector(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    guest = await create_user(db_session, email="guest@example.com")
    event = await create_event(db_session)
    await sign_in(client, db_session, guest, now=clock.now())

    forbidden = await client.post(f"/api/v1/events/{event.id}/check-in", json={})
    assert_response(forbidden, 422)

    forbidden = await client.post(
        f"/api/v1/events/{event.id}/check-in",
        json={"registrationId": str(uuid4())},
    )
    assert_response(forbidden, 403)


async def test_cancelled_registrations_cannot_be_checked_in(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    staff = await create_user(db_session, email="staff@example.com")
    attendee = await create_user(db_session, email="attendee@example.com")
    event = await create_event(db_session)
    registration = await create_registration(
        db_session,
        event,
        attendee,
        status=RegistrationStatus.CANCELLED,
    )
    await create_event_staff(db_session, event, staff, role=EventRole.STAFF)
    await sign_in(client, db_session, staff, now=clock.now())

    response = await client.post(
        f"/api/v1/events/{event.id}/check-in",
        json={"registrationId": str(registration.id)},
    )

    assert_response(response, 404)
