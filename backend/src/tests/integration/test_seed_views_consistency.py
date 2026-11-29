"""Seed sanity through the API views the frontend actually calls."""

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.events.models import Event
from app.seed import PUBLISHED_EVENT_SLUG, seed
from app.users.models import User
from tests.integration.helpers import FROZEN_NOW
from tests.support import FrozenClock
from tests.utils import assert_response, sign_in


@pytest.fixture
def clock() -> FrozenClock:
    # After SEED_AT, so the seeded sessions and check-ins are in the past.
    return FrozenClock(FROZEN_NOW)


async def test_seeded_published_event_views_are_non_empty_and_consistent(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    await seed(db_session)

    event = await db_session.scalar(select(Event).where(Event.slug == PUBLISHED_EVENT_SLUG))
    admin = await db_session.scalar(select(User).where(User.email == "admin@demo.telekom.test"))
    assert event is not None
    assert admin is not None

    await sign_in(client, db_session, admin, now=clock.now())

    attendees = await client.get(f"/api/v1/events/{event.id}/registrations")
    assert_response(attendees, 200)
    attendee_body = attendees.json()
    assert attendee_body["total"] == 4
    assert len(attendee_body["items"]) == 4
    assert attendee_body["checkedInCount"] == 2
    assert sum(1 for item in attendee_body["items"] if item["checkedInAt"]) == 2
    assert {item["passCode"] for item in attendee_body["items"]} == {
        "DT-DEMO-0001",
        "DT-DEMO-0002",
        "DT-DEMO-0003",
        "DT-DEMO-0004",
    }
    assert {item["email"] for item in attendee_body["items"]} == {
        "attendee1@demo.telekom.test",
        "attendee2@demo.telekom.test",
        "attendee3@demo.telekom.test",
        "attendee4@demo.telekom.test",
    }

    staff = await client.get(f"/api/v1/events/{event.id}/staff")
    assert_response(staff, 200)
    staff_body = staff.json()
    assert staff_body["total"] == 2
    assert staff_body["checkedInCount"] == 1
    assert sum(1 for item in staff_body["items"] if item["checkedInAt"]) == 1
    by_email = {item["email"]: item for item in staff_body["items"]}
    assert set(by_email) == {
        "lead@demo.telekom.test",
        "staff@demo.telekom.test",
    }
    assert by_email["lead@demo.telekom.test"]["roleLabel"] == "Event Lead"
    assert by_email["lead@demo.telekom.test"]["checkedInAt"] is not None
    assert by_email["staff@demo.telekom.test"]["roleLabel"] == "Check-in Desk"
    assert by_email["staff@demo.telekom.test"]["checkedInAt"] is None

    client.cookies.clear()
    feed = await client.get(f"/api/v1/events/{event.id}/notifications")
    assert_response(feed, 200)
    feed_body = feed.json()
    assert feed_body["total"] == 1
    assert feed_body["items"][0]["title"] == "Welcome to the Tech Summit"
    assert "check-in desk" in feed_body["items"][0]["body"]
