"""Reconcile and delivery of personal-plan reminders (#101)."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agenda.enums import SessionStatus
from app.agenda.models import AgendaItem
from app.agenda.schemas import SessionUpdate
from app.agenda.service import AgendaService
from app.core.config import get_settings
from app.events.enums import EventStatus
from app.events.models import Event
from app.notifications.enums import NotificationStatus, NotificationType
from app.notifications.models import ScheduledNotification
from app.notifications.service import NotificationService
from app.participation.enums import RegistrationStatus
from app.participation.models import EventRegistration
from app.participation.service import ParticipationService
from app.users.models import User, UserStatus
from app.users.schemas import UserRead
from app.users.service import UserService
from tests.factories import (
    create_agenda_item,
    create_agenda_selection,
    create_event,
    create_push_subscription,
    create_registration,
    create_room,
    create_session,
    create_user,
    create_venue,
)
from tests.support import FakeEmailSender, FakeWebPushSender
from tests.utils import assert_response, sign_in

NOW = datetime(2026, 5, 1, 8, 0, tzinfo=UTC)
START = datetime(2026, 5, 1, 9, 0, tzinfo=UTC)
LEAD = timedelta(minutes=15)
DELIVERY_NOW = START - LEAD


def unique_email(prefix: str = "plan") -> str:
    return f"{prefix}-{uuid4().hex[:8]}@example.com"


async def scenario(
    session: AsyncSession,
    *,
    start_at: datetime = START,
    notifications_enabled: bool = True,
    status: UserStatus = UserStatus.ACTIVE,
) -> tuple[User, Event, AgendaItem]:
    user = await create_user(
        session,
        email=unique_email(),
        notifications_enabled=notifications_enabled,
        status=status,
    )
    event = await create_event(session)
    await create_registration(session, event, user)
    item = await create_agenda_item(session, event, start_at=start_at)
    await create_agenda_selection(session, user, item)
    return user, event, item


async def set_selection(
    session: AsyncSession,
    user: User,
    item: AgendaItem,
) -> None:
    await create_agenda_selection(session, user, item)
    await session.flush()


async def sync(
    session: AsyncSession,
    *,
    now: datetime = NOW,
    lead_minutes: int = 15,
):
    settings = get_settings().model_copy(update={"reminder_lead_minutes": lead_minutes})
    return await NotificationService(session).sync_plan_notifications(
        now=now,
        settings=settings,
    )


async def deliver(
    session: AsyncSession,
    *,
    now: datetime = DELIVERY_NOW,
    push_sender: FakeWebPushSender,
    email_sender: FakeEmailSender,
):
    return await NotificationService(session).deliver_due(
        now=now,
        push_sender=push_sender,
        email_sender=email_sender,
        settings=get_settings(),
    )


async def rows(session: AsyncSession) -> list[ScheduledNotification]:
    statement = (
        select(ScheduledNotification)
        .order_by(ScheduledNotification.dedupe_key.asc())
        .execution_options(populate_existing=True)
    )
    return list((await session.scalars(statement)).all())


async def reminder_row(
    session: AsyncSession,
    user: User,
    item: AgendaItem,
) -> ScheduledNotification:
    row = await session.scalar(
        select(ScheduledNotification)
        .where(
            ScheduledNotification.dedupe_key == f"{user.id}:{item.id}:SLOT_REMINDER",
        )
        .execution_options(populate_existing=True)
    )
    assert row is not None
    return row


def change_rows(all_rows: list[ScheduledNotification]) -> list[ScheduledNotification]:
    return [row for row in all_rows if row.type == NotificationType.SCHEDULE_CHANGE]


async def test_sync_creates_one_reminder_per_selection(
    db_session: AsyncSession,
) -> None:
    user, event, item = await scenario(db_session)

    result = await sync(db_session)

    assert result.reminders == 1
    all_rows = await rows(db_session)
    assert len(all_rows) == 1
    row = all_rows[0]
    assert row.type == NotificationType.SLOT_REMINDER
    assert row.dedupe_key == f"{user.id}:{item.id}:SLOT_REMINDER"
    assert row.status == NotificationStatus.SCHEDULED
    assert row.channel.value == "PUSH"
    assert row.send_at == START - LEAD
    assert row.params == {
        "eventId": str(event.id),
        "title": item.title,
        "startAt": START.isoformat(),
        "endAt": (START + timedelta(hours=1)).isoformat(),
        "timezone": event.timezone,
        "room": None,
        "track": None,
    }


async def test_sync_twice_keeps_one_row(db_session: AsyncSession) -> None:
    user, _, item = await scenario(db_session)

    first = await sync(db_session)
    second = await sync(db_session)

    assert first.reminders == 1
    assert second.reminders == 0
    all_rows = await rows(db_session)
    assert len(all_rows) == 1
    assert all_rows[0].id == (await reminder_row(db_session, user, item)).id


@pytest.mark.parametrize(
    "reason",
    ["past_slot", "cancelled_session", "disabled_user", "inactive_user"],
)
async def test_sync_creates_no_reminder_for_an_ineligible_pair(
    db_session: AsyncSession,
    reason: str,
) -> None:
    if reason == "past_slot":
        await scenario(db_session, start_at=NOW - timedelta(hours=1))
    elif reason == "cancelled_session":
        _, _, item = await scenario(db_session)
        await create_session(db_session, item, status=SessionStatus.CANCELLED)
    elif reason == "disabled_user":
        await scenario(db_session, notifications_enabled=False)
    else:
        await scenario(db_session, status=UserStatus.BLOCKED)

    result = await sync(db_session)

    assert result.reminders == 0
    assert await rows(db_session) == []


async def test_cancelled_registration_never_creates_or_revives_a_reminder(
    db_session: AsyncSession,
) -> None:
    user, event, item = await scenario(db_session)
    await sync(db_session)
    registration = await db_session.scalar(
        select(EventRegistration).where(
            EventRegistration.user_id == user.id,
            EventRegistration.event_id == event.id,
        )
    )
    assert registration is not None
    registration.status = RegistrationStatus.CANCELLED
    await db_session.flush()

    first = await sync(db_session)
    second = await sync(db_session)

    assert first.reminders == 0
    assert first.cancelled == 1
    assert (second.reminders, second.changes, second.cancelled) == (0, 0, 0)
    row = await reminder_row(db_session, user, item)
    assert row.status == NotificationStatus.CANCELLED


@pytest.mark.parametrize(
    "event_status",
    [EventStatus.DRAFT, EventStatus.CANCELLED],
)
async def test_unpublished_event_never_creates_or_revives_a_reminder(
    db_session: AsyncSession,
    event_status: EventStatus,
) -> None:
    user, event, item = await scenario(db_session)
    await sync(db_session)
    event.status = event_status
    await db_session.flush()

    first = await sync(db_session)
    second = await sync(db_session)

    assert first.reminders == 0
    assert first.cancelled == 1
    assert (second.reminders, second.changes, second.cancelled) == (0, 0, 0)
    row = await reminder_row(db_session, user, item)
    assert row.status == NotificationStatus.CANCELLED


async def test_sync_cancels_the_reminder_after_selection_removal(
    db_session: AsyncSession,
) -> None:
    user, _, item = await scenario(db_session)
    await sync(db_session)

    await ParticipationService(db_session).remove_plan_item(
        user_id=user.id,
        agenda_item_id=item.id,
    )
    result = await sync(db_session)

    assert result.cancelled == 1
    row = await reminder_row(db_session, user, item)
    assert row.status == NotificationStatus.CANCELLED


async def test_sync_never_cancels_a_sent_reminder(db_session: AsyncSession) -> None:
    user, _, item = await scenario(db_session)
    await sync(db_session)
    row = await reminder_row(db_session, user, item)
    row.status = NotificationStatus.SENT
    await db_session.flush()

    await ParticipationService(db_session).remove_plan_item(
        user_id=user.id,
        agenda_item_id=item.id,
    )
    result = await sync(db_session)

    assert result.cancelled == 0
    assert (await reminder_row(db_session, user, item)).status == NotificationStatus.SENT


async def test_sync_revives_a_cancelled_reminder_on_re_add(
    db_session: AsyncSession,
) -> None:
    user, _, item = await scenario(db_session)
    await sync(db_session)
    await ParticipationService(db_session).remove_plan_item(
        user_id=user.id,
        agenda_item_id=item.id,
    )
    await sync(db_session)
    assert (await reminder_row(db_session, user, item)).status == (NotificationStatus.CANCELLED)

    new_start = START + timedelta(hours=1)
    item.time_slot.start_at = new_start
    item.time_slot.end_at = new_start + timedelta(hours=1)
    await db_session.flush()
    await set_selection(db_session, user, item)
    result = await sync(db_session)

    assert result.reminders == 1
    row = await reminder_row(db_session, user, item)
    assert row.status == NotificationStatus.SCHEDULED
    assert row.send_at == new_start - LEAD
    assert row.dedupe_key == f"{user.id}:{item.id}:SLOT_REMINDER"


async def test_moving_an_item_updates_the_reminder_and_notifies_every_selector(
    db_session: AsyncSession,
) -> None:
    user, event, item = await scenario(db_session)
    second = await create_user(db_session, email=unique_email("second"))
    await create_registration(db_session, event, second)
    await create_agenda_selection(db_session, second, item)
    other = await create_user(db_session, email=unique_email("other"))
    await create_registration(db_session, event, other)
    await db_session.flush()
    await sync(db_session)

    new_start = START + timedelta(hours=2)
    item.time_slot.start_at = new_start
    item.time_slot.end_at = new_start + timedelta(hours=1)
    await db_session.flush()
    result = await sync(db_session)

    assert result.reminders == 2
    assert result.changes == 2
    all_rows = await rows(db_session)
    changes = change_rows(all_rows)
    assert len(changes) == 2
    assert {change.user_id for change in changes} == {user.id, second.id}
    for change in changes:
        assert change.send_at == NOW
        assert change.status == NotificationStatus.SCHEDULED
        assert change.dedupe_key.endswith(":SCHEDULE_CHANGE")
    reminder = await reminder_row(db_session, user, item)
    assert reminder.send_at == new_start - LEAD
    assert not any(row.user_id == other.id for row in all_rows)


async def test_title_change_notifies_without_moving_the_reminder(
    db_session: AsyncSession,
) -> None:
    user, _, item = await scenario(db_session)
    await sync(db_session)
    original_send_at = (await reminder_row(db_session, user, item)).send_at

    item.title = "Renamed keynote"
    await db_session.flush()
    result = await sync(db_session)

    assert result.changes == 1
    changes = change_rows(await rows(db_session))
    assert len(changes) == 1
    assert changes[0].params["title"] == "Renamed keynote"
    reminder = await reminder_row(db_session, user, item)
    assert reminder.send_at == original_send_at
    assert reminder.params["title"] == "Renamed keynote"


async def test_room_change_produces_one_schedule_change(
    db_session: AsyncSession,
) -> None:
    venue = await create_venue(db_session)
    room_a = await create_room(db_session, venue, name="Room A")
    room_b = await create_room(db_session, venue, name="Room B")
    user = await create_user(db_session, email=unique_email())
    event = await create_event(db_session, venue=venue)
    await create_registration(db_session, event, user)
    item = await create_agenda_item(db_session, event, start_at=START)
    await create_session(db_session, item, room=room_a)
    await create_agenda_selection(db_session, user, item)
    await db_session.flush()
    await sync(db_session)
    assert (await reminder_row(db_session, user, item)).params["room"] == "Room A"

    creator = await db_session.get(User, event.created_by_id)
    assert creator is not None
    await AgendaService(db_session).update_session(
        item.id,
        SessionUpdate(room_id=room_b.id),
        UserRead.model_validate(creator),
    )
    result = await sync(db_session)

    assert result.changes == 1
    changes = change_rows(await rows(db_session))
    assert len(changes) == 1
    assert changes[0].params["room"] == "Room B"
    assert (await reminder_row(db_session, user, item)).params["room"] == "Room B"


async def test_removed_selection_never_produces_a_schedule_change(
    db_session: AsyncSession,
) -> None:
    user, _, item = await scenario(db_session)
    await sync(db_session)

    await ParticipationService(db_session).remove_plan_item(
        user_id=user.id,
        agenda_item_id=item.id,
    )
    new_start = START + timedelta(hours=2)
    item.time_slot.start_at = new_start
    item.time_slot.end_at = new_start + timedelta(hours=1)
    await db_session.flush()
    result = await sync(db_session)

    assert result.cancelled == 1
    assert result.changes == 0
    row = await reminder_row(db_session, user, item)
    assert row.status == NotificationStatus.CANCELLED
    assert change_rows(await rows(db_session)) == []


async def test_deleting_the_item_cancels_the_reminder(
    db_session: AsyncSession,
) -> None:
    user, _, item = await scenario(db_session)
    await sync(db_session)

    await db_session.execute(delete(AgendaItem).where(AgendaItem.id == item.id))
    await db_session.flush()
    result = await sync(db_session)

    assert result.cancelled == 1
    row = await reminder_row(db_session, user, item)
    assert row.agenda_item_id is None
    assert row.status == NotificationStatus.CANCELLED


async def test_delivery_sends_push_and_does_not_email(
    db_session: AsyncSession,
    email_sender: FakeEmailSender,
    web_push_sender: FakeWebPushSender,
) -> None:
    user, _, item = await scenario(db_session)
    subscription = await create_push_subscription(db_session, user)
    await sync(db_session)

    result = await deliver(
        db_session,
        push_sender=web_push_sender,
        email_sender=email_sender,
    )

    assert result.sent == 1
    assert result.failed == 0
    assert email_sender.messages == []
    assert len(web_push_sender.sends) == 1
    assert web_push_sender.sends[0]["endpoint"] == subscription.endpoint
    row = await reminder_row(db_session, user, item)
    assert row.status == NotificationStatus.SENT
    assert row.channel.value == "PUSH"


async def test_delivery_falls_back_to_email_without_a_subscription(
    db_session: AsyncSession,
    email_sender: FakeEmailSender,
    web_push_sender: FakeWebPushSender,
) -> None:
    user, _, item = await scenario(db_session)
    await sync(db_session)

    result = await deliver(
        db_session,
        push_sender=web_push_sender,
        email_sender=email_sender,
    )

    assert result.sent == 1
    assert len(email_sender.messages) == 1
    assert email_sender.messages[0].subject == f"Reminder: {item.title}"
    row = await reminder_row(db_session, user, item)
    assert row.status == NotificationStatus.SENT
    assert row.channel.value == "EMAIL"


async def test_delivery_falls_back_to_email_when_push_raises(
    db_session: AsyncSession,
    email_sender: FakeEmailSender,
) -> None:
    user, _, item = await scenario(db_session)
    await create_push_subscription(db_session, user)
    await sync(db_session)
    failing_push = FakeWebPushSender()
    failing_push.fail = True

    result = await deliver(
        db_session,
        push_sender=failing_push,
        email_sender=email_sender,
    )

    assert result.sent == 1
    assert result.failed == 0
    assert len(email_sender.messages) == 1
    assert (await reminder_row(db_session, user, item)).channel.value == "EMAIL"


async def test_delivery_revokes_a_gone_endpoint_and_emails(
    db_session: AsyncSession,
    email_sender: FakeEmailSender,
    web_push_sender: FakeWebPushSender,
) -> None:
    user, _, item = await scenario(db_session)
    subscription = await create_push_subscription(db_session, user)
    await sync(db_session)
    web_push_sender.mark_gone(subscription.endpoint)

    result = await deliver(
        db_session,
        push_sender=web_push_sender,
        email_sender=email_sender,
    )

    await db_session.refresh(subscription)
    assert result.sent == 1
    assert subscription.revoked_at is not None
    assert len(email_sender.messages) == 1
    assert (await reminder_row(db_session, user, item)).channel.value == "EMAIL"


async def test_one_bad_row_does_not_sink_the_delivery_batch(
    db_session: AsyncSession,
    email_sender: FakeEmailSender,
    web_push_sender: FakeWebPushSender,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import app.notifications.service as notification_service

    user, event, item = await scenario(db_session)
    second = await create_agenda_item(
        db_session,
        event,
        start_at=START,
        title="Second slot",
        order=1,
    )
    await create_agenda_selection(db_session, user, second)
    await db_session.flush()
    await sync(db_session)

    original = notification_service.render_slot_reminder

    def raise_for_first(recipient, event_summary, agenda_item, *, app_url):
        if agenda_item.id == item.id:
            raise RuntimeError("render boom")
        return original(recipient, event_summary, agenda_item, app_url=app_url)

    monkeypatch.setattr(
        notification_service,
        "render_slot_reminder",
        raise_for_first,
    )
    result = await deliver(
        db_session,
        push_sender=web_push_sender,
        email_sender=email_sender,
    )

    assert result.sent == 1
    assert result.failed == 1
    failed_row = await reminder_row(db_session, user, item)
    assert failed_row.status == NotificationStatus.FAILED
    assert failed_row.error is not None
    assert "render boom" in failed_row.error
    assert (await reminder_row(db_session, user, second)).status == (NotificationStatus.SENT)


async def test_revoke_failure_does_not_fail_a_sent_delivery(
    db_session: AsyncSession,
    email_sender: FakeEmailSender,
    web_push_sender: FakeWebPushSender,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    user, _, item = await scenario(db_session)
    subscription = await create_push_subscription(db_session, user)
    await sync(db_session)
    web_push_sender.mark_gone(subscription.endpoint)

    async def fail_revoke(
        self: UserService,
        *,
        user_id,
        subscription_id,
        now,
    ) -> None:
        raise RuntimeError("revoke boom")

    monkeypatch.setattr(UserService, "revoke_push_target", fail_revoke)
    result = await deliver(
        db_session,
        push_sender=web_push_sender,
        email_sender=email_sender,
    )

    assert result.sent == 1
    assert result.failed == 0
    assert len(email_sender.messages) == 1
    assert (await reminder_row(db_session, user, item)).status == (NotificationStatus.SENT)


async def test_delivery_never_sends_the_same_row_twice(
    db_session: AsyncSession,
    email_sender: FakeEmailSender,
    web_push_sender: FakeWebPushSender,
) -> None:
    user, _, _ = await scenario(db_session)
    await create_push_subscription(db_session, user)
    await sync(db_session)

    first = await deliver(
        db_session,
        push_sender=web_push_sender,
        email_sender=email_sender,
    )
    second = await deliver(
        db_session,
        push_sender=web_push_sender,
        email_sender=email_sender,
    )

    assert first.sent == 1
    assert second.sent == 0
    assert email_sender.messages == []
    assert len(web_push_sender.sends) == 1


@pytest.mark.parametrize(
    "reason",
    [
        "inactive_user",
        "notifications_disabled",
        "no_selection",
        "unpublished_event",
        "cancelled_registration",
        "past_start",
    ],
)
async def test_delivery_cancels_without_sending_an_ineligible_row(
    db_session: AsyncSession,
    email_sender: FakeEmailSender,
    web_push_sender: FakeWebPushSender,
    reason: str,
) -> None:
    user, event, item = await scenario(db_session)
    subscription = await create_push_subscription(db_session, user)
    await sync(db_session)

    if reason == "inactive_user":
        user.status = UserStatus.BLOCKED
    elif reason == "notifications_disabled":
        user.notifications_enabled = False
    elif reason == "no_selection":
        await ParticipationService(db_session).remove_plan_item(
            user_id=user.id,
            agenda_item_id=item.id,
        )
    elif reason == "unpublished_event":
        event.status = EventStatus.DRAFT
    elif reason == "cancelled_registration":
        registration = await db_session.scalar(
            select(EventRegistration).where(
                EventRegistration.user_id == user.id,
                EventRegistration.event_id == event.id,
            )
        )
        assert registration is not None
        registration.status = RegistrationStatus.CANCELLED
    await db_session.flush()

    now = START + timedelta(minutes=1) if reason == "past_start" else DELIVERY_NOW
    result = await deliver(
        db_session,
        now=now,
        push_sender=web_push_sender,
        email_sender=email_sender,
    )

    assert result.cancelled == 1
    assert result.sent == 0
    assert email_sender.messages == []
    assert web_push_sender.sends == []
    row = await reminder_row(db_session, user, item)
    assert row.status == NotificationStatus.CANCELLED
    assert subscription.revoked_at is None


@pytest.mark.parametrize(
    "status",
    [NotificationStatus.CANCELLED, NotificationStatus.FAILED],
)
async def test_delivery_never_sends_a_cancelled_or_failed_row(
    db_session: AsyncSession,
    email_sender: FakeEmailSender,
    web_push_sender: FakeWebPushSender,
    status: NotificationStatus,
) -> None:
    user, _, item = await scenario(db_session)
    await sync(db_session)
    row = await reminder_row(db_session, user, item)
    row.status = status
    await db_session.flush()

    result = await deliver(
        db_session,
        push_sender=web_push_sender,
        email_sender=email_sender,
    )

    assert result.sent == 0
    assert email_sender.messages == []
    assert web_push_sender.sends == []


async def test_http_put_selection_creates_a_reminder(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    user = await create_user(db_session, email=unique_email())
    event = await create_event(db_session)
    await create_registration(db_session, event, user)
    item = await create_agenda_item(db_session, event, start_at=START)
    await sign_in(client, db_session, user)

    response = await client.put(f"/api/v1/users/me/agenda-selections/{item.id}")

    assert_response(response, 201)
    result = await sync(db_session)
    assert result.reminders == 1
    assert (await reminder_row(db_session, user, item)).status == (NotificationStatus.SCHEDULED)


async def test_http_delete_selection_cancels_the_reminder(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    user, _, item = await scenario(db_session)
    await sign_in(client, db_session, user)
    await sync(db_session)

    response = await client.delete(f"/api/v1/users/me/agenda-selections/{item.id}")

    assert_response(response, 204)
    result = await sync(db_session)
    assert result.cancelled == 1
    assert (await reminder_row(db_session, user, item)).status == (NotificationStatus.CANCELLED)
