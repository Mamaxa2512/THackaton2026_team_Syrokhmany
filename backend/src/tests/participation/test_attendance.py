"""QR pass codes, attendee check-in and check-in undo."""

from datetime import datetime

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.organizers.enums import EventRole, OrganizerRole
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


async def test_registration_pass_code_is_unique_and_stable(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    user = await create_user(db_session, email="ada@example.com")
    first_event = await create_event(db_session)
    second_event = await create_event(db_session)
    await sign_in(client, db_session, user, now=clock.now())

    first = await client.put(f"/api/v1/events/{first_event.id}/registrations/me")
    second = await client.put(f"/api/v1/events/{second_event.id}/registrations/me")
    repeated = await client.put(f"/api/v1/events/{first_event.id}/registrations/me")

    assert_response(first, 201)
    assert_response(second, 201)
    assert_response(repeated, 200)
    first_code = first.json()["passCode"]
    second_code = second.json()["passCode"]
    assert first_code.startswith("DT-")
    assert len(first_code) == 15
    assert first_code != second_code
    assert repeated.json()["passCode"] == first_code


async def test_attendee_list_includes_email_pass_code_and_checked_in_count(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    organizer = await create_organizer(db_session)
    owner = await create_user(db_session, email="owner@example.com")
    await create_membership(db_session, organizer, owner, role=OrganizerRole.OWNER)
    event = await create_event(db_session, organizer=organizer)

    ada = await create_user(db_session, email="ada@example.com", name="Ada")
    grace = await create_user(db_session, email="grace@example.com", name="Grace")
    attendant = await create_registration(
        db_session,
        event,
        ada,
        status=RegistrationStatus.ATTENDED,
        checked_in_at=clock.now(),
    )
    await create_registration(db_session, event, grace)
    await sign_in(client, db_session, owner, now=clock.now())

    response = await client.get(f"/api/v1/events/{event.id}/registrations")

    assert_response(response, 200)
    body = response.json()
    assert body["total"] == 2
    assert body["checkedInCount"] == 1
    by_email = {item["email"]: item for item in body["items"]}
    assert by_email["ada@example.com"]["name"] == "Ada"
    assert by_email["ada@example.com"]["passCode"] == attendant.pass_code
    assert by_email["ada@example.com"]["checkedInAt"] is not None
    assert by_email["grace@example.com"]["passCode"] != attendant.pass_code


async def test_checked_in_count_is_event_wide_not_page_wide(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    staff = await create_user(db_session, email="staff@example.com")
    event = await create_event(db_session)
    attendee = await create_user(db_session, email="ada@example.com")
    await create_registration(
        db_session,
        event,
        attendee,
        status=RegistrationStatus.ATTENDED,
        checked_in_at=clock.now(),
    )
    for index in range(2):
        other = await create_user(db_session, email=f"other-{index}@example.com")
        await create_registration(db_session, event, other)
    await create_event_staff(db_session, event, staff, role=EventRole.STAFF)
    await sign_in(client, db_session, staff, now=clock.now())

    response = await client.get(
        f"/api/v1/events/{event.id}/registrations",
        params={"limit": 1},
    )

    assert_response(response, 200)
    body = response.json()
    assert body["total"] == 3
    assert len(body["items"]) == 1
    assert body["checkedInCount"] == 1


async def test_unrelated_user_cannot_list_attendees(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    user = await create_user(db_session, email="guest@example.com")
    event = await create_event(db_session)
    await sign_in(client, db_session, user, now=clock.now())

    response = await client.get(f"/api/v1/events/{event.id}/registrations")

    assert_response(response, 403)
    assert response.json()["error"]["code"] == "event_access_denied"


async def test_staff_of_another_event_cannot_list_attendees(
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


async def test_check_in_by_pass_code_and_registration_id(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    staff = await create_user(db_session, email="staff@example.com")
    event = await create_event(db_session)
    ada = await create_user(db_session, email="ada@example.com", name="Ada")
    grace = await create_user(db_session, email="grace@example.com", name="Grace")
    ada_registration = await create_registration(db_session, event, ada)
    grace_registration = await create_registration(db_session, event, grace)
    await create_event_staff(db_session, event, staff, role=EventRole.STAFF)
    await sign_in(client, db_session, staff, now=clock.now())

    by_code = await client.post(
        f"/api/v1/events/{event.id}/check-in",
        json={"passCode": f"  {ada_registration.pass_code.lower()}  "},
    )
    by_id = await client.post(
        f"/api/v1/events/{event.id}/check-in",
        json={"registrationId": str(grace_registration.id)},
    )

    assert_response(by_code, 200)
    body = by_code.json()
    assert body["registrationId"] == str(ada_registration.id)
    assert body["userId"] == str(ada.id)
    assert body["name"] == "Ada"
    assert body["email"] == "ada@example.com"
    assert body["passCode"] == ada_registration.pass_code
    assert body["status"] == RegistrationStatus.ATTENDED.value
    assert datetime.fromisoformat(body["checkedInAt"]) == clock.now()
    assert body["alreadyCheckedIn"] is False

    assert_response(by_id, 200)
    assert by_id.json()["passCode"] == grace_registration.pass_code
    assert by_id.json()["alreadyCheckedIn"] is False


async def test_repeated_check_in_keeps_the_original_timestamp(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    staff = await create_user(db_session, email="staff@example.com")
    event = await create_event(db_session)
    attendee = await create_user(db_session, email="ada@example.com", name="Ada")
    registration = await create_registration(db_session, event, attendee)
    await create_event_staff(db_session, event, staff, role=EventRole.LEAD)
    await sign_in(client, db_session, staff, now=clock.now())
    payload = {"registrationId": str(registration.id)}

    first = await client.post(f"/api/v1/events/{event.id}/check-in", json=payload)
    clock.advance(hours=2)
    second = await client.post(f"/api/v1/events/{event.id}/check-in", json=payload)

    assert_response(first, 200)
    assert_response(second, 200)
    assert first.json()["alreadyCheckedIn"] is False
    assert second.json()["alreadyCheckedIn"] is True
    assert second.json()["checkedInAt"] == first.json()["checkedInAt"]


async def test_check_in_for_another_event_is_not_found(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    staff = await create_user(db_session, email="staff@example.com")
    own_event = await create_event(db_session)
    other_event = await create_event(db_session)
    attendee = await create_user(db_session, email="ada@example.com")
    registration = await create_registration(db_session, other_event, attendee)
    await create_event_staff(db_session, own_event, staff, role=EventRole.STAFF)
    await sign_in(client, db_session, staff, now=clock.now())

    by_code = await client.post(
        f"/api/v1/events/{own_event.id}/check-in",
        json={"passCode": registration.pass_code},
    )
    by_id = await client.post(
        f"/api/v1/events/{own_event.id}/check-in",
        json={"registrationId": str(registration.id)},
    )

    assert_response(by_code, 404)
    assert by_code.json()["error"]["code"] == "registration_not_found"
    assert_response(by_id, 404)
    assert by_id.json()["error"]["code"] == "registration_not_found"


async def test_check_in_requires_an_identifier(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    staff = await create_user(db_session, email="staff@example.com")
    event = await create_event(db_session)
    await create_event_staff(db_session, event, staff, role=EventRole.STAFF)
    await sign_in(client, db_session, staff, now=clock.now())

    response = await client.post(f"/api/v1/events/{event.id}/check-in", json={})

    assert_response(response, 422)
    assert response.json()["error"]["code"] == "validation_error"


async def test_unrelated_user_cannot_check_in(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    user = await create_user(db_session, email="guest@example.com")
    event = await create_event(db_session)
    attendee = await create_user(db_session, email="ada@example.com")
    registration = await create_registration(db_session, event, attendee)
    await sign_in(client, db_session, user, now=clock.now())

    response = await client.post(
        f"/api/v1/events/{event.id}/check-in",
        json={"registrationId": str(registration.id)},
    )

    assert_response(response, 403)


async def test_undo_check_in_restores_confirmed_and_is_idempotent(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    staff = await create_user(db_session, email="staff@example.com")
    event = await create_event(db_session)
    attendee = await create_user(db_session, email="ada@example.com", name="Ada")
    registration = await create_registration(db_session, event, attendee)
    await create_event_staff(db_session, event, staff, role=EventRole.STAFF)
    await sign_in(client, db_session, staff, now=clock.now())
    await client.post(
        f"/api/v1/events/{event.id}/check-in",
        json={"registrationId": str(registration.id)},
    )
    url = f"/api/v1/events/{event.id}/registrations/{registration.id}/check-in"

    first = await client.delete(url)
    second = await client.delete(url)

    assert_response(first, 204)
    assert_response(second, 204)
    attendees = await client.get(f"/api/v1/events/{event.id}/registrations")
    assert_response(attendees, 200)
    body = attendees.json()
    assert body["checkedInCount"] == 0
    assert body["items"][0]["checkedInAt"] is None
    assert body["items"][0]["status"] == RegistrationStatus.CONFIRMED.value


async def test_undo_for_unknown_registration_is_not_found(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    staff = await create_user(db_session, email="staff@example.com")
    event = await create_event(db_session)
    other_event = await create_event(db_session)
    attendee = await create_user(db_session, email="ada@example.com")
    registration = await create_registration(db_session, other_event, attendee)
    await create_event_staff(db_session, event, staff, role=EventRole.STAFF)
    await sign_in(client, db_session, staff, now=clock.now())

    response = await client.delete(
        f"/api/v1/events/{event.id}/registrations/{registration.id}/check-in"
    )

    assert_response(response, 404)
    assert response.json()["error"]["code"] == "registration_not_found"


async def test_check_in_rejects_a_cancelled_registration(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    staff = await create_user(db_session, email="staff@example.com")
    event = await create_event(db_session)
    attendee = await create_user(db_session, email="ada@example.com")
    registration = await create_registration(
        db_session,
        event,
        attendee,
        status=RegistrationStatus.CANCELLED,
    )
    await create_event_staff(db_session, event, staff, role=EventRole.STAFF)
    await sign_in(client, db_session, staff, now=clock.now())

    by_id = await client.post(
        f"/api/v1/events/{event.id}/check-in",
        json={"registrationId": str(registration.id)},
    )
    by_code = await client.post(
        f"/api/v1/events/{event.id}/check-in",
        json={"passCode": registration.pass_code},
    )

    assert_response(by_id, 409)
    assert by_id.json()["error"]["code"] == "registration_not_checkinable"
    assert_response(by_code, 409)
    assert by_code.json()["error"]["code"] == "registration_not_checkinable"
    await db_session.refresh(registration)
    assert registration.status == RegistrationStatus.CANCELLED
    assert registration.checked_in_at is None


async def test_undo_does_not_resurrect_a_cancelled_registration(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    staff = await create_user(db_session, email="staff@example.com")
    event = await create_event(db_session)
    attendee = await create_user(db_session, email="ada@example.com")
    registration = await create_registration(
        db_session,
        event,
        attendee,
        status=RegistrationStatus.CANCELLED,
    )
    await create_event_staff(db_session, event, staff, role=EventRole.STAFF)
    await sign_in(client, db_session, staff, now=clock.now())

    response = await client.delete(
        f"/api/v1/events/{event.id}/registrations/{registration.id}/check-in"
    )

    assert_response(response, 204)
    await db_session.refresh(registration)
    assert registration.status == RegistrationStatus.CANCELLED
    assert registration.checked_in_at is None


async def test_undo_keeps_a_never_checked_in_confirmed_registration(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    staff = await create_user(db_session, email="staff@example.com")
    event = await create_event(db_session)
    attendee = await create_user(db_session, email="ada@example.com")
    registration = await create_registration(db_session, event, attendee)
    await create_event_staff(db_session, event, staff, role=EventRole.STAFF)
    await sign_in(client, db_session, staff, now=clock.now())

    response = await client.delete(
        f"/api/v1/events/{event.id}/registrations/{registration.id}/check-in"
    )

    assert_response(response, 204)
    await db_session.refresh(registration)
    assert registration.status == RegistrationStatus.CONFIRMED
    assert registration.checked_in_at is None
