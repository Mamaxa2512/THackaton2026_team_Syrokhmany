"""Broadcast audience targeting and the public updates feed."""

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.events.enums import EventStatus
from app.participation.enums import RegistrationStatus
from tests import factories
from tests.integration.helpers import (
    FROZEN_NOW,
    assert_error,
    create_team_event,
    unique_email,
)
from tests.support import FakeEmailSender, FrozenClock
from tests.utils import assert_response, sign_in


@pytest.fixture
def clock() -> FrozenClock:
    return FrozenClock(FROZEN_NOW)


async def test_broadcasts_reach_only_the_selected_audience_and_the_feed_is_public(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
    email_sender: FakeEmailSender,
) -> None:
    team = await create_team_event(db_session, title="Targeted summit")
    other_team = await create_team_event(db_session, title="Foreign summit")
    event = team.event

    registered = await factories.create_user(
        db_session,
        email=unique_email("registered"),
        notifications_enabled=True,
    )
    await factories.create_registration(db_session, event, registered)

    cancelled = await factories.create_user(db_session, email=unique_email("cancelled"))
    await factories.create_registration(
        db_session,
        event,
        cancelled,
        status=RegistrationStatus.CANCELLED,
    )

    item = await factories.create_agenda_item(db_session, event, title="Matching plan")
    planner = await factories.create_user(db_session, email=unique_email("planner"))
    await factories.create_agenda_selection(db_session, planner, item)

    foreign_item = await factories.create_agenda_item(
        db_session,
        other_team.event,
        title="Foreign plan",
    )
    foreign_planner = await factories.create_user(
        db_session,
        email=unique_email("foreign-planner"),
    )
    await factories.create_agenda_selection(db_session, foreign_planner, foreign_item)

    await sign_in(client, db_session, team.owner, now=clock.now())

    all_registered = await client.post(
        f"/api/v1/events/{event.id}/notifications",
        json={
            "audience": "ALL_REGISTERED",
            "title": "Doors open",
            "body": "Doors open at 08:30.",
            "sendEmail": True,
            "sendWebPush": False,
        },
    )
    assert_response(all_registered, 202)
    assert all_registered.json()["recipientCount"] == 1
    assert {message.to for message in email_sender.messages} == {registered.email}

    clock.advance(minutes=5)
    email_sender.messages.clear()
    session_plans = await client.post(
        f"/api/v1/events/{event.id}/notifications",
        json={
            "audience": "SESSION_PLANS",
            "title": "Room change",
            "body": "The matching session moved to Room B.",
            "sendEmail": True,
            "sendWebPush": False,
        },
    )
    assert_response(session_plans, 202)
    assert session_plans.json()["recipientCount"] == 1
    assert [message.to for message in email_sender.messages] == [planner.email]

    client.cookies.clear()
    public_feed = await client.get(f"/api/v1/events/{event.id}/notifications")
    assert_response(public_feed, 200)
    feed_body = public_feed.json()
    assert feed_body["total"] == 2
    assert [item["title"] for item in feed_body["items"]] == ["Room change", "Doors open"]

    draft_team = await create_team_event(
        db_session,
        status=EventStatus.DRAFT,
        title="Draft summit",
    )
    draft_feed = await client.get(f"/api/v1/events/{draft_team.event.id}/notifications")
    assert_error(draft_feed, 404, "event_not_found")
