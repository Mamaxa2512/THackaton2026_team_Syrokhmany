from datetime import UTC, datetime

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.notifications.enums import (
    BroadcastDeliveryStatus,
    DeliveryChannel,
    NotificationStatus,
    NotificationType,
)
from app.notifications.models import (
    EventBroadcastDelivery,
    EventUpdate,
    EventUpdatePreference,
    ScheduledNotification,
)
from app.notifications.service import NotificationService
from app.notifications.updates_service import EventUpdateService
from app.participation.models import AgendaSelection
from tests.factories import (
    create_agenda_item,
    create_agenda_selection,
    create_event,
    create_event_staff,
    create_push_subscription,
    create_registration,
    create_user,
)
from tests.support import FakeEmailSender, FakeWebPushSender, FrozenClock
from tests.utils import assert_response, sign_in


@pytest.fixture
def clock() -> FrozenClock:
    return FrozenClock(datetime(2026, 11, 29, 12, tzinfo=UTC))


async def test_public_updates_and_per_event_preferences(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    owner = await create_user(db_session, email="update-owner@example.com")
    attendee = await create_user(db_session, email="update-attendee@example.com")
    event = await create_event(db_session, created_by=owner)
    await create_registration(db_session, event, attendee)

    empty_feed = await client.get(f"/api/v1/events/{event.id}/notifications")
    assert_response(empty_feed, 200)
    assert empty_feed.json() == {"items": [], "total": 0, "limit": 50, "offset": 0}

    unauthorized_preferences = await client.get(
        f"/api/v1/events/{event.id}/notification-preferences"
    )
    assert_response(unauthorized_preferences, 401)

    await sign_in(client, db_session, attendee, now=clock.now())
    defaults = await client.get(f"/api/v1/events/{event.id}/notification-preferences")
    assert_response(defaults, 200)
    assert defaults.json() == {
        "eventId": str(event.id),
        "scheduleChanges": True,
        "reminders": True,
        "announcements": True,
        "partnersOffers": False,
    }

    changed = await client.patch(
        f"/api/v1/events/{event.id}/notification-preferences",
        json={"announcements": False, "reminders": False},
    )
    assert_response(changed, 200)
    assert changed.json()["announcements"] is False
    assert changed.json()["reminders"] is False

    await sign_in(client, db_session, owner, token="owner-token", now=clock.now())
    broadcast = await client.post(
        f"/api/v1/events/{event.id}/notifications",
        json={
            "audience": "ALL_REGISTERED",
            "body": "  Doors open at 9.  ",
            "sendEmail": True,
            "sendWebPush": False,
        },
    )
    assert_response(broadcast, 202)
    assert broadcast.json()["recipientCount"] == 0
    assert broadcast.json()["body"] == "Doors open at 9."

    feed = await client.get(f"/api/v1/events/{event.id}/notifications")
    assert_response(feed, 200)
    assert feed.json()["items"][0]["body"] == "Doors open at 9."

    updates = list(
        await db_session.scalars(select(EventUpdate).where(EventUpdate.event_id == event.id))
    )
    deliveries = list(
        await db_session.scalars(
            select(EventBroadcastDelivery).where(
                EventBroadcastDelivery.event_update_id == updates[0].id
            )
        )
    )
    assert len(updates) == 1
    assert deliveries == []


async def test_session_plan_broadcast_queues_and_delivers_selected_attendees(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
    email_sender: FakeEmailSender,
    web_push_sender: FakeWebPushSender,
) -> None:
    owner = await create_user(db_session, email="plan-owner@example.com")
    selected = await create_user(db_session, email="selected@example.com")
    unselected = await create_user(db_session, email="unselected@example.com")
    event = await create_event(db_session, created_by=owner)
    await create_registration(db_session, event, selected)
    await create_registration(db_session, event, unselected)
    item = await create_agenda_item(db_session, event)
    await create_agenda_selection(db_session, selected, item)
    await create_push_subscription(db_session, selected)

    await sign_in(client, db_session, owner, now=clock.now())
    response = await client.post(
        f"/api/v1/events/{event.id}/notifications",
        json={
            "audience": "SESSION_PLANS",
            "body": "The keynote room changed.",
            "sendEmail": True,
            "sendWebPush": True,
        },
    )
    assert_response(response, 202)
    assert response.json()["recipientCount"] == 1

    rows = list(
        await db_session.scalars(
            select(EventBroadcastDelivery).where(
                EventBroadcastDelivery.event_update_id == response.json()["id"]
            )
        )
    )
    assert {row.user_id for row in rows} == {selected.id}
    assert len(rows) == 2
    assert all(row.status == BroadcastDeliveryStatus.QUEUED for row in rows)

    result = await EventUpdateService(db_session).deliver_queued(
        now=clock.now(),
        settings=get_settings(),
        email_sender=email_sender,
        push_sender=web_push_sender,
    )

    assert result.sent == 2
    assert result.failed == result.cancelled == 0
    assert [message.to for message in email_sender.messages] == [selected.email]
    assert len(web_push_sender.sends) == 1
    assert "The keynote room changed." in web_push_sender.sends[0]["payload"]
    assert all(row.status == BroadcastDeliveryStatus.SENT for row in rows)

    repeated = await EventUpdateService(db_session).deliver_queued(
        now=clock.now(),
        settings=get_settings(),
        email_sender=email_sender,
        push_sender=web_push_sender,
    )
    assert repeated.sent == repeated.failed == repeated.cancelled == 0
    assert len(email_sender.messages) == 1
    assert len(web_push_sender.sends) == 1


async def test_only_event_staff_can_broadcast_and_empty_channels_are_rejected(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    owner = await create_user(db_session, email="staff-owner@example.com")
    staff = await create_user(db_session, email="event-staff@example.com")
    attendee = await create_user(db_session, email="ordinary-attendee@example.com")
    event = await create_event(db_session, created_by=owner)
    await create_event_staff(db_session, event, staff)
    await create_registration(db_session, event, attendee)

    await sign_in(client, db_session, attendee, now=clock.now())
    forbidden = await client.post(
        f"/api/v1/events/{event.id}/notifications",
        json={
            "audience": "ALL_REGISTERED",
            "body": "Important update",
            "sendEmail": True,
            "sendWebPush": False,
        },
    )
    assert_response(forbidden, 403)

    await sign_in(client, db_session, staff, token="staff-token", now=clock.now())
    accepted = await client.post(
        f"/api/v1/events/{event.id}/notifications",
        json={
            "audience": "ALL_REGISTERED",
            "body": "Important update",
            "sendEmail": True,
            "sendWebPush": False,
        },
    )
    assert_response(accepted, 202)
    assert accepted.json()["recipientCount"] == 1

    no_channel = await client.post(
        f"/api/v1/events/{event.id}/notifications",
        json={
            "audience": "ALL_REGISTERED",
            "body": "Important update",
            "sendEmail": False,
            "sendWebPush": False,
        },
    )
    assert_response(no_channel, 422)


async def test_queued_plan_broadcast_is_cancelled_after_attendee_unplans(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
    email_sender: FakeEmailSender,
    web_push_sender: FakeWebPushSender,
) -> None:
    owner = await create_user(db_session, email="unplan-owner@example.com")
    attendee = await create_user(db_session, email="unplan-attendee@example.com")
    event = await create_event(db_session, created_by=owner)
    await create_registration(db_session, event, attendee)
    item = await create_agenda_item(db_session, event)
    await create_agenda_selection(db_session, attendee, item)

    await sign_in(client, db_session, owner, now=clock.now())
    response = await client.post(
        f"/api/v1/events/{event.id}/notifications",
        json={
            "audience": "SESSION_PLANS",
            "body": "Schedule update",
            "sendEmail": True,
            "sendWebPush": True,
        },
    )
    assert_response(response, 202)

    selection = await db_session.scalar(
        select(AgendaSelection).where(
            AgendaSelection.user_id == attendee.id,
            AgendaSelection.agenda_item_id == item.id,
        )
    )
    assert selection is not None
    await db_session.delete(selection)
    await db_session.flush()

    result = await EventUpdateService(db_session).deliver_queued(
        now=clock.now(),
        settings=get_settings(),
        email_sender=email_sender,
        push_sender=web_push_sender,
    )

    assert result.cancelled == 2
    assert result.sent == result.failed == 0
    assert email_sender.messages == []
    assert web_push_sender.sends == []


async def test_muted_schedule_changes_are_cancelled_by_the_notification_worker(
    db_session: AsyncSession,
    clock: FrozenClock,
    email_sender: FakeEmailSender,
    web_push_sender: FakeWebPushSender,
) -> None:
    attendee = await create_user(db_session, email="muted-attendee@example.com")
    event = await create_event(db_session)
    await create_registration(db_session, event, attendee)
    item = await create_agenda_item(db_session, event)
    await create_agenda_selection(db_session, attendee, item)
    db_session.add(
        EventUpdatePreference(
            event_id=event.id,
            user_id=attendee.id,
            schedule_changes=False,
        )
    )
    notification = ScheduledNotification(
        user_id=attendee.id,
        event_id=event.id,
        agenda_item_id=item.id,
        type=NotificationType.SCHEDULE_CHANGE,
        dedupe_key=f"{attendee.id}:{item.id}:SCHEDULE_CHANGE",
        params={},
        send_at=clock.now(),
        status=NotificationStatus.SCHEDULED,
        channel=DeliveryChannel.PUSH,
    )
    db_session.add(notification)
    await db_session.flush()

    result = await NotificationService(db_session).deliver_due(
        now=clock.now(),
        settings=get_settings(),
        email_sender=email_sender,
        push_sender=web_push_sender,
    )

    assert result.cancelled == 1
    assert result.sent == result.failed == 0
    assert notification.status == NotificationStatus.CANCELLED
    assert email_sender.messages == []
    assert web_push_sender.sends == []
