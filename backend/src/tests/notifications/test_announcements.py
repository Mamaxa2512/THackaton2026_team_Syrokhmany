"""Event updates feed and organizer broadcasts (BACKEND_TODO 2.1).

The feed is public for a published event; the broadcast needs organizer-team or
single-event staff access and fans out synchronously through the injected
transports. Every instant is explicit; nothing reads the wall clock.
"""

import json
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.events.enums import EventStatus, EventVisibility
from app.events.models import Event
from app.notifications.enums import AnnouncementAudience
from app.notifications.models import EventAnnouncement
from app.organizers.enums import EventRole, OrganizerRole
from app.participation.enums import RegistrationStatus
from app.users.models import PushSubscription, User
from tests import factories
from tests.helpers import authenticate
from tests.support import FakeEmailSender, FakeWebPushSender, FrozenClock
from tests.utils import assert_response

NOW = datetime(2026, 5, 1, 12, 0, tzinfo=UTC)
FEED_PATH = "/api/v1/events/{event_id}/notifications"


@pytest.fixture
def clock() -> FrozenClock:
    return FrozenClock(NOW)


def unique_email(prefix: str = "announcement") -> str:
    return f"{prefix}-{uuid4().hex[:8]}@example.com"


async def organizer_event(
    session: AsyncSession,
    *,
    status: EventStatus = EventStatus.PUBLISHED,
) -> tuple[User, Event]:
    """An event owned by a team with one owner."""
    owner = await factories.create_user(session, email=unique_email("owner"))
    organizer = await factories.create_organizer(session)
    await factories.create_membership(session, organizer, owner, role=OrganizerRole.OWNER)
    event = await factories.create_event(
        session,
        organizer=organizer,
        created_by=owner,
        status=status,
    )
    return owner, event


async def add_announcement(
    session: AsyncSession,
    event: Event,
    *,
    title: str,
    sent_at: datetime,
    body: str = "The venue changed.",
    audience: AnnouncementAudience = AnnouncementAudience.ALL_REGISTERED,
) -> EventAnnouncement:
    """Insert a feed entry directly, with an explicit `sent_at`."""
    author = await factories.create_user(session, email=unique_email("author"))
    return await factories.create(
        session,
        EventAnnouncement,
        event_id=event.id,
        created_by_id=author.id,
        title=title,
        body=body,
        audience=audience,
        recipient_count=0,
        sent_at=sent_at,
    )


def payload(**overrides: Any) -> dict[str, Any]:
    values: dict[str, Any] = {
        "audience": "ALL_REGISTERED",
        "body": "Keynote starts in 10 minutes in Hall A.",
        "sendEmail": True,
        "sendWebPush": True,
    }
    values.update(overrides)
    return values


def parse_instant(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


async def test_feed_hides_a_draft_event(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    _, event = await organizer_event(db_session, status=EventStatus.DRAFT)

    response = await client.get(FEED_PATH.format(event_id=event.id))

    assert_response(response, 404)


async def test_feed_lists_published_updates_newest_first(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    _, event = await organizer_event(db_session)
    await add_announcement(
        db_session, event, title="Older update", sent_at=NOW - timedelta(hours=2)
    )
    await add_announcement(
        db_session, event, title="Newer update", sent_at=NOW - timedelta(hours=1)
    )

    response = await client.get(FEED_PATH.format(event_id=event.id))

    assert_response(response, 200)
    body = response.json()
    assert body["total"] == 2
    assert body["limit"] == 50
    assert body["offset"] == 0
    assert [item["title"] for item in body["items"]] == ["Newer update", "Older update"]
    first = body["items"][0]
    assert first["eventId"] == str(event.id)
    assert first["channel"] == "ANNOUNCEMENT"
    assert first["body"] == "The venue changed."
    assert parse_instant(first["sentAt"]) == NOW - timedelta(hours=1)


async def test_feed_is_paginated(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    _, event = await organizer_event(db_session)
    for index in range(3):
        await add_announcement(
            db_session,
            event,
            title=f"Update {index}",
            sent_at=NOW - timedelta(hours=3 - index),
        )

    response = await client.get(
        FEED_PATH.format(event_id=event.id),
        params={"limit": 2, "offset": 1},
    )

    assert_response(response, 200)
    body = response.json()
    assert body["total"] == 3
    assert body["limit"] == 2
    assert body["offset"] == 1
    assert [item["title"] for item in body["items"]] == ["Update 1", "Update 0"]


async def test_feed_returns_only_this_event(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    _, event = await organizer_event(db_session)
    _, other = await organizer_event(db_session)
    await add_announcement(db_session, event, title="Mine", sent_at=NOW)
    await add_announcement(db_session, other, title="Theirs", sent_at=NOW)

    response = await client.get(FEED_PATH.format(event_id=event.id))

    assert_response(response, 200)
    body = response.json()
    assert body["total"] == 1
    assert [item["title"] for item in body["items"]] == ["Mine"]


async def test_broadcast_returns_202_and_lands_in_the_feed(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    owner, event = await organizer_event(db_session)
    attendee = await factories.create_user(db_session, email=unique_email("attendee"))
    await factories.create_registration(db_session, event, attendee)
    await authenticate(client, db_session, clock, owner)

    response = await client.post(
        FEED_PATH.format(event_id=event.id),
        json=payload(title="Schedule update", body="Edge AI workshop moved to Lab 3."),
    )

    assert_response(response, 202)
    body = response.json()
    assert body["recipientCount"] == 1
    assert parse_instant(body["sentAt"]) == NOW

    feed = await client.get(FEED_PATH.format(event_id=event.id))
    assert_response(feed, 200)
    items = feed.json()["items"]
    assert len(items) == 1
    assert items[0]["id"] == body["id"]
    assert items[0]["title"] == "Schedule update"
    assert items[0]["body"] == "Edge AI workshop moved to Lab 3."
    assert items[0]["channel"] == "ANNOUNCEMENT"


async def test_broadcast_requires_authentication(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    _, event = await organizer_event(db_session)

    response = await client.post(FEED_PATH.format(event_id=event.id), json=payload())

    assert_response(response, 401)


async def test_broadcast_rejects_an_unrelated_user(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    _, event = await organizer_event(db_session)
    outsider = await factories.create_user(db_session, email=unique_email("outsider"))
    await authenticate(client, db_session, clock, outsider)

    response = await client.post(FEED_PATH.format(event_id=event.id), json=payload())

    assert_response(response, 403)


async def test_event_staff_may_broadcast(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    _, event = await organizer_event(db_session)
    staff = await factories.create_user(db_session, email=unique_email("staff"))
    await factories.create_event_staff(db_session, event, staff, role=EventRole.STAFF)
    await authenticate(client, db_session, clock, staff)

    response = await client.post(FEED_PATH.format(event_id=event.id), json=payload())

    assert_response(response, 202)


async def test_all_registered_targets_active_attendees(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
    email_sender: FakeEmailSender,
) -> None:
    owner, event = await organizer_event(db_session)
    confirmed = await factories.create_user(db_session, email=unique_email("confirmed"))
    attended = await factories.create_user(db_session, email=unique_email("attended"))
    cancelled = await factories.create_user(db_session, email=unique_email("cancelled"))
    disabled = await factories.create_user(
        db_session,
        email=unique_email("disabled"),
        notifications_enabled=False,
    )
    await factories.create_registration(db_session, event, confirmed)
    await factories.create_registration(
        db_session,
        event,
        attended,
        status=RegistrationStatus.ATTENDED,
    )
    await factories.create_registration(
        db_session,
        event,
        cancelled,
        status=RegistrationStatus.CANCELLED,
    )
    await factories.create_registration(db_session, event, disabled)
    await authenticate(client, db_session, clock, owner)

    response = await client.post(FEED_PATH.format(event_id=event.id), json=payload())

    assert_response(response, 202)
    assert response.json()["recipientCount"] == 2
    assert {message.to for message in email_sender.messages} == {
        confirmed.email,
        attended.email,
    }


async def test_session_plans_targets_only_this_event(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
    email_sender: FakeEmailSender,
) -> None:
    owner, event = await organizer_event(db_session)
    _, other = await organizer_event(db_session)
    item = await factories.create_agenda_item(db_session, event)
    other_item = await factories.create_agenda_item(db_session, other)

    planner = await factories.create_user(db_session, email=unique_email("planner"))
    await factories.create_agenda_selection(db_session, planner, item)
    other_planner = await factories.create_user(db_session, email=unique_email("other-planner"))
    await factories.create_agenda_selection(db_session, other_planner, other_item)
    registered_without_plan = await factories.create_user(
        db_session,
        email=unique_email("no-plan"),
    )
    await factories.create_registration(db_session, event, registered_without_plan)
    silent_planner = await factories.create_user(
        db_session,
        email=unique_email("silent-planner"),
        notifications_enabled=False,
    )
    await factories.create_agenda_selection(db_session, silent_planner, item)
    await authenticate(client, db_session, clock, owner)

    response = await client.post(
        FEED_PATH.format(event_id=event.id),
        json=payload(audience="SESSION_PLANS"),
    )

    assert_response(response, 202)
    assert response.json()["recipientCount"] == 1
    assert [message.to for message in email_sender.messages] == [planner.email]


async def test_session_plans_excludes_cancelled_attendees(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
    email_sender: FakeEmailSender,
) -> None:
    owner, event = await organizer_event(db_session)
    _, other = await organizer_event(db_session)
    item = await factories.create_agenda_item(db_session, event)
    other_item = await factories.create_agenda_item(db_session, other)

    confirmed = await factories.create_user(db_session, email=unique_email("confirmed"))
    await factories.create_registration(db_session, event, confirmed)
    await factories.create_agenda_selection(db_session, confirmed, item)

    cancelled = await factories.create_user(db_session, email=unique_email("cancelled"))
    await factories.create_registration(
        db_session,
        event,
        cancelled,
        status=RegistrationStatus.CANCELLED,
    )
    await factories.create_agenda_selection(db_session, cancelled, item)

    elsewhere = await factories.create_user(db_session, email=unique_email("elsewhere"))
    await factories.create_registration(db_session, other, elsewhere)
    await factories.create_agenda_selection(db_session, elsewhere, other_item)
    await authenticate(client, db_session, clock, owner)

    response = await client.post(
        FEED_PATH.format(event_id=event.id),
        json=payload(audience="SESSION_PLANS"),
    )

    assert_response(response, 202)
    assert response.json()["recipientCount"] == 1
    assert [message.to for message in email_sender.messages] == [confirmed.email]


async def test_feed_hides_a_published_private_event(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    _, event = await organizer_event(db_session)
    event.visibility = EventVisibility.PRIVATE
    await db_session.flush()

    response = await client.get(FEED_PATH.format(event_id=event.id))

    assert_response(response, 404)
    assert response.json()["error"]["code"] == "event_not_found"


async def test_feed_shows_a_published_public_event(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    _, event = await organizer_event(db_session)
    event.visibility = EventVisibility.PUBLIC
    await db_session.flush()
    await add_announcement(db_session, event, title="Public update", sent_at=NOW)

    response = await client.get(FEED_PATH.format(event_id=event.id))

    assert_response(response, 200)
    assert [item["title"] for item in response.json()["items"]] == ["Public update"]


async def test_channel_flags_are_respected(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
    email_sender: FakeEmailSender,
    web_push_sender: FakeWebPushSender,
) -> None:
    owner, event = await organizer_event(db_session)
    attendee = await factories.create_user(db_session, email=unique_email("attendee"))
    await factories.create_registration(db_session, event, attendee)
    await factories.create_push_subscription(db_session, attendee)
    await authenticate(client, db_session, clock, owner)

    push_only = await client.post(
        FEED_PATH.format(event_id=event.id),
        json=payload(sendEmail=False, sendWebPush=True),
    )
    assert_response(push_only, 202)
    assert email_sender.messages == []
    assert len(web_push_sender.sends) == 1

    email_only = await client.post(
        FEED_PATH.format(event_id=event.id),
        json=payload(sendEmail=True, sendWebPush=False),
    )
    assert_response(email_only, 202)
    assert len(email_sender.messages) == 1
    assert len(web_push_sender.sends) == 1


async def test_both_channels_disabled_is_rejected(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    owner, event = await organizer_event(db_session)
    await authenticate(client, db_session, clock, owner)

    response = await client.post(
        FEED_PATH.format(event_id=event.id),
        json=payload(sendEmail=False, sendWebPush=False),
    )

    assert_response(response, 422)


async def test_missing_body_is_rejected(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    owner, event = await organizer_event(db_session)
    await authenticate(client, db_session, clock, owner)

    response = await client.post(
        FEED_PATH.format(event_id=event.id),
        json={"audience": "ALL_REGISTERED"},
    )

    assert_response(response, 422)


async def test_title_defaults_when_omitted(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    owner, event = await organizer_event(db_session)
    await authenticate(client, db_session, clock, owner)

    response = await client.post(FEED_PATH.format(event_id=event.id), json=payload())

    assert_response(response, 202)
    feed = await client.get(FEED_PATH.format(event_id=event.id))
    assert feed.json()["items"][0]["title"] == "Event update"


async def test_push_reaches_every_target_with_the_announcement_payload(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
    web_push_sender: FakeWebPushSender,
) -> None:
    owner, event = await organizer_event(db_session)
    attendee = await factories.create_user(db_session, email=unique_email("attendee"))
    await factories.create_registration(db_session, event, attendee)
    first = await factories.create_push_subscription(db_session, attendee)
    second = await factories.create_push_subscription(db_session, attendee)
    await authenticate(client, db_session, clock, owner)

    response = await client.post(
        FEED_PATH.format(event_id=event.id),
        json=payload(title="Doors open", body="Doors open at 08:30.", sendEmail=False),
    )

    assert_response(response, 202)
    announcement_id = response.json()["id"]
    assert {send["endpoint"] for send in web_push_sender.sends} == {
        first.endpoint,
        second.endpoint,
    }
    for send in web_push_sender.sends:
        decoded = json.loads(send["payload"])
        assert decoded["title"] == "Doors open"
        assert decoded["body"] == "Doors open at 08:30."
        assert decoded["url"].endswith(f"/events/{event.slug}")
        assert decoded["tag"] == f"announcement:{announcement_id}"


async def test_gone_push_target_is_revoked(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
    web_push_sender: FakeWebPushSender,
) -> None:
    owner, event = await organizer_event(db_session)
    attendee = await factories.create_user(db_session, email=unique_email("attendee"))
    await factories.create_registration(db_session, event, attendee)
    subscription = await factories.create_push_subscription(db_session, attendee)
    web_push_sender.mark_gone(subscription.endpoint)
    await authenticate(client, db_session, clock, owner)

    response = await client.post(
        FEED_PATH.format(event_id=event.id),
        json=payload(sendEmail=False),
    )

    assert_response(response, 202)
    refreshed = await db_session.get(PushSubscription, subscription.id)
    assert refreshed is not None
    await db_session.refresh(refreshed)
    assert refreshed.revoked_at == NOW


async def test_broadcast_persists_the_announcement_row(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    owner, event = await organizer_event(db_session)
    await authenticate(client, db_session, clock, owner)

    response = await client.post(
        FEED_PATH.format(event_id=event.id),
        json=payload(title="Venue change"),
    )

    assert_response(response, 202)
    row = await db_session.get(EventAnnouncement, UUID(response.json()["id"]))
    assert row is not None
    assert row.event_id == event.id
    assert row.created_by_id == owner.id
    assert row.title == "Venue change"
    assert row.audience == AnnouncementAudience.ALL_REGISTERED
    assert row.recipient_count == 0
    assert row.sent_at == NOW
