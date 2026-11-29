"""One attendee's journey through auth, registration, attendance and feedback.

This flow deliberately crosses several domains (auth, users, participation,
notifications, events) so the HTTP contract is exercised end to end instead of
per endpoint.
"""

from datetime import timedelta
from uuid import UUID

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.participation.enums import RegistrationStatus
from app.users.models import User
from tests.auth.helpers import sign_in as sign_in_with_code
from tests.helpers import authenticate
from tests.integration.helpers import FROZEN_NOW, create_team_event, parse_instant
from tests.support import FakeEmailSender, FrozenClock
from tests.utils import assert_response
from tests.utils import sign_in as sign_in_with_session


@pytest.fixture
def clock() -> FrozenClock:
    return FrozenClock(FROZEN_NOW)


async def test_attendee_journey_from_code_sign_in_to_feedback(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
    email_sender: FakeEmailSender,
) -> None:
    team = await create_team_event(
        db_session,
        start_at=clock.now() - timedelta(days=2),
        end_at=clock.now() - timedelta(days=1),
        title="Attendee journey summit",
    )
    event = team.event
    attendee_email = "journey.attendee@example.com"

    signed_in = await sign_in_with_code(client, email_sender, email=attendee_email)
    assert_response(signed_in, 201)
    attendee_id = UUID(signed_in.json()["user"]["id"])

    profile = await client.patch(
        "/api/v1/users/me",
        json={"name": "Journey Attendee", "timezone": "Europe/Berlin"},
    )
    assert_response(profile, 200)
    assert profile.json()["name"] == "Journey Attendee"

    registration = await client.put(f"/api/v1/events/{event.id}/registrations/me")
    assert_response(registration, 201)
    pass_code = registration.json()["passCode"]
    assert pass_code.startswith("DT-")
    assert registration.json()["status"] == RegistrationStatus.CONFIRMED.value

    mine = await client.get("/api/v1/users/me/registrations")
    assert_response(mine, 200)
    mine_item = mine.json()["items"][0]
    assert mine_item["eventId"] == str(event.id)
    assert mine_item["passCode"] == pass_code
    assert mine_item["feedbackSubmitted"] is False
    assert mine_item["checkedInAt"] is None

    await sign_in_with_session(client, db_session, team.owner, now=clock.now())
    attendees = await client.get(f"/api/v1/events/{event.id}/registrations")
    assert_response(attendees, 200)
    attendee_list = attendees.json()
    assert attendee_list["checkedInCount"] == 0
    by_email = {item["email"]: item for item in attendee_list["items"]}
    listed = by_email[attendee_email]
    assert listed["name"] == "Journey Attendee"
    assert listed["passCode"] == pass_code
    assert listed["status"] == RegistrationStatus.CONFIRMED.value
    assert listed["checkedInAt"] is None

    checked_in = await client.post(
        f"/api/v1/events/{event.id}/check-in",
        json={"passCode": pass_code},
    )
    assert_response(checked_in, 200)
    check_in_body = checked_in.json()
    assert check_in_body["registrationId"] == registration.json()["id"]
    assert check_in_body["email"] == attendee_email
    assert check_in_body["passCode"] == pass_code
    assert check_in_body["status"] == RegistrationStatus.ATTENDED.value
    assert check_in_body["alreadyCheckedIn"] is False
    assert parse_instant(check_in_body["checkedInAt"]) == clock.now()

    refreshed = await client.get(f"/api/v1/events/{event.id}/registrations")
    assert_response(refreshed, 200)
    refreshed_body = refreshed.json()
    assert refreshed_body["checkedInCount"] == 1
    refreshed_item = {item["email"]: item for item in refreshed_body["items"]}[attendee_email]
    assert refreshed_item["status"] == RegistrationStatus.ATTENDED.value
    assert parse_instant(refreshed_item["checkedInAt"]) == clock.now()

    clock.advance(hours=2)
    repeated = await client.post(
        f"/api/v1/events/{event.id}/check-in",
        json={"passCode": pass_code},
    )
    assert_response(repeated, 200)
    assert repeated.json()["alreadyCheckedIn"] is True
    assert repeated.json()["checkedInAt"] == check_in_body["checkedInAt"]

    after_repeat = await client.get(f"/api/v1/events/{event.id}/registrations")
    assert_response(after_repeat, 200)
    after_body = after_repeat.json()
    assert after_body["checkedInCount"] == 1
    assert after_body["total"] == 1

    attendee = await db_session.get(User, attendee_id)
    assert attendee is not None
    await authenticate(client, db_session, clock, attendee)

    feedback = await client.put(
        f"/api/v1/events/{event.id}/feedback/me",
        json={
            "overallRating": 5,
            "venueRating": 4,
            "comment": "Smooth check-in.",
        },
    )
    assert_response(feedback, 200)
    assert feedback.json()["eventId"] == str(event.id)
    assert feedback.json()["overallRating"] == 5
    assert parse_instant(feedback.json()["submittedAt"]) == clock.now()

    mine_after = await client.get("/api/v1/users/me/registrations")
    assert_response(mine_after, 200)
    mine_after_item = mine_after.json()["items"][0]
    assert mine_after_item["feedbackSubmitted"] is True
    assert mine_after_item["checkedInAt"] is not None
