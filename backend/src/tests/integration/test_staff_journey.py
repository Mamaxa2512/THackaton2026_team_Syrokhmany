"""The staff journey: assignment by email, roster access and event scoping."""

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.organizers.enums import EventRole
from app.organizers.models import EventStaff
from tests import factories
from tests.helpers import authenticate
from tests.integration.helpers import (
    FROZEN_NOW,
    assert_error,
    create_team_event,
    parse_instant,
    unique_email,
)
from tests.support import FrozenClock
from tests.utils import assert_response


@pytest.fixture
def clock() -> FrozenClock:
    return FrozenClock(FROZEN_NOW)


async def test_assigned_staff_self_checks_in_but_cannot_manage_or_cross_events(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    team = await create_team_event(db_session, title="Staffed summit")
    other_team = await create_team_event(db_session, title="Other summit")
    event = team.event

    staff_user = await factories.create_user(
        db_session,
        email=unique_email("desk"),
        name="Desk Staff",
    )

    await authenticate(client, db_session, clock, team.owner)
    assigned = await client.post(
        f"/api/v1/events/{event.id}/staff",
        json={"email": staff_user.email, "roleLabel": "Check-in Desk"},
    )
    assert_response(assigned, 201)
    assert assigned.json()["userId"] == str(staff_user.id)
    assert assigned.json()["roleLabel"] == "Check-in Desk"
    assert assigned.json()["checkedInAt"] is None
    assert assigned.headers["location"] == f"/api/v1/events/{event.id}/staff/{staff_user.id}"
    staff_row = await db_session.scalar(
        select(EventStaff).where(
            EventStaff.event_id == event.id,
            EventStaff.user_id == staff_user.id,
        )
    )
    assert staff_row is not None
    assert staff_row.role == EventRole.STAFF

    await authenticate(client, db_session, clock, staff_user)
    roster = await client.get(f"/api/v1/events/{event.id}/staff")
    assert_response(roster, 200)
    assert roster.json()["total"] == 1
    assert roster.json()["checkedInCount"] == 0
    assert roster.json()["items"][0]["userId"] == str(staff_user.id)

    arrived = await client.put(f"/api/v1/events/{event.id}/staff/me/check-in")
    assert_response(arrived, 200)
    assert arrived.json()["name"] == "Desk Staff"
    assert parse_instant(arrived.json()["checkedInAt"]) == clock.now()

    roster_after = await client.get(f"/api/v1/events/{event.id}/staff")
    assert_response(roster_after, 200)
    assert roster_after.json()["checkedInCount"] == 1

    cannot_assign = await client.post(
        f"/api/v1/events/{event.id}/staff",
        json={"email": unique_email("another"), "roleLabel": "Door"},
    )
    assert_error(cannot_assign, 403, "event_access_denied")

    cannot_remove = await client.delete(f"/api/v1/events/{event.id}/staff/{team.owner.id}")
    assert_error(cannot_remove, 403, "event_access_denied")

    clock.advance(minutes=15)
    broadcast = await client.post(
        f"/api/v1/events/{event.id}/notifications",
        json={
            "audience": "ALL_REGISTERED",
            "body": "Check-in desk closes at 18:00.",
            "sendEmail": True,
            "sendWebPush": False,
        },
    )
    assert_response(broadcast, 202)
    assert broadcast.json()["recipientCount"] == 0

    cross_event = await client.post(
        f"/api/v1/events/{other_team.event.id}/notifications",
        json={
            "audience": "ALL_REGISTERED",
            "body": "This must not be sent.",
            "sendEmail": True,
            "sendWebPush": False,
        },
    )
    assert_error(cross_event, 403, "event_access_denied")

    feed = await client.get(f"/api/v1/events/{event.id}/notifications")
    assert_response(feed, 200)
    assert feed.json()["total"] == 1
    assert feed.json()["items"][0]["body"] == "Check-in desk closes at 18:00."

    other_feed = await client.get(f"/api/v1/events/{other_team.event.id}/notifications")
    assert_response(other_feed, 200)
    assert other_feed.json()["total"] == 0
