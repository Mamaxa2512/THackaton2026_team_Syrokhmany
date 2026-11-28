"""Independent acceptance and edge coverage for plan notifications (#101).

These tests exercise the guarantees from the issue through the public HTTP API
and the scheduler/worker boundary rather than only the service internals:
exact row shape, reconcile idempotency, removal/re-add, delivery idempotency,
concurrent claims, the push/email matrix, fan-out isolation, cancellation,
the due boundary, lead-time clamping, stale plans and rendering.

Every instant is explicit; nothing reads the wall clock.
"""

import asyncio
import json
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.agenda.models import AgendaItem
from app.core.config import Settings, get_settings
from app.core.enums import Language
from app.events.models import Event
from app.notifications.enums import DeliveryChannel, NotificationStatus, NotificationType
from app.notifications.models import ScheduledNotification
from app.notifications.repository import NotificationRepository
from app.notifications.service import DeliverySummary, NotificationService, SyncSummary
from app.organizers.enums import OrganizerRole
from app.organizers.models import Organizer, OrganizerMembership
from app.participation.models import AgendaSelection, EventRegistration
from app.users.models import User
from tests.factories import (
    create_agenda_item,
    create_agenda_selection,
    create_event,
    create_membership,
    create_organizer,
    create_push_subscription,
    create_registration,
    create_scheduled_notification,
    create_user,
)
from tests.support import FakeEmailSender, FakeWebPushSender
from tests.utils import assert_response, sign_in

NOW = datetime(2026, 5, 1, 8, 0, tzinfo=UTC)
START = datetime(2026, 5, 1, 9, 0, tzinfo=UTC)
LEAD = timedelta(minutes=15)
DELIVERY_NOW = START - LEAD


def unique_email(prefix: str = "acceptance") -> str:
    return f"{prefix}-{uuid4().hex[:8]}@example.com"


def settings_with_lead(minutes: int = 15) -> Settings:
    return get_settings().model_copy(update={"reminder_lead_minutes": minutes})


async def sync(
    session: AsyncSession,
    *,
    now: datetime = NOW,
    lead_minutes: int = 15,
) -> SyncSummary:
    return await NotificationService(session).sync_plan_notifications(
        now=now,
        settings=settings_with_lead(lead_minutes),
    )


async def deliver(
    session: AsyncSession,
    *,
    now: datetime = DELIVERY_NOW,
    push_sender: FakeWebPushSender,
    email_sender: FakeEmailSender,
) -> DeliverySummary:
    return await NotificationService(session).deliver_due(
        now=now,
        push_sender=push_sender,
        email_sender=email_sender,
        settings=settings_with_lead(),
    )


async def plan_scenario(
    session: AsyncSession,
    *,
    start_at: datetime = START,
    title: str = "Opening keynote",
    user_values: dict[str, object] | None = None,
) -> tuple[User, Event, AgendaItem]:
    """A registered user whose personal plan holds one future slot."""
    user = await create_user(
        session,
        email=unique_email(),
        **(user_values or {}),
    )
    event = await create_event(session)
    await create_registration(session, event, user)
    item = await create_agenda_item(session, event, start_at=start_at, title=title)
    await create_agenda_selection(session, user, item)
    return user, event, item


async def all_rows(session: AsyncSession) -> list[ScheduledNotification]:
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


# --- Acceptance: creation, idempotency, removal ---------------------------------


async def test_http_selection_creates_one_exact_reminder_and_sync_is_idempotent(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    """AC1 + dedupeKey/type/channel/send_at: one row, exact shape, no duplicate."""
    user = await create_user(db_session, email=unique_email())
    event = await create_event(db_session)
    await create_registration(db_session, event, user)
    item = await create_agenda_item(db_session, event, start_at=START)
    await sign_in(client, db_session, user)

    created = await client.put(f"/api/v1/users/me/agenda-selections/{item.id}")
    assert_response(created, 201)

    first = await sync(db_session)
    second = await sync(db_session)

    assert first.reminders == 1
    assert second.reminders == 0
    rows = await all_rows(db_session)
    assert len(rows) == 1
    row = rows[0]
    assert row.dedupe_key == f"{user.id}:{item.id}:SLOT_REMINDER"
    assert row.type == NotificationType.SLOT_REMINDER
    assert row.status == NotificationStatus.SCHEDULED
    assert row.channel == DeliveryChannel.PUSH
    assert row.send_at == START - LEAD


async def test_http_remove_cancels_and_re_add_revives_the_same_dedupe_key(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    """AC2: removal through the API cancels; re-adding schedules the same row."""
    user, _, item = await plan_scenario(db_session)
    await sign_in(client, db_session, user)
    await sync(db_session)
    original = await reminder_row(db_session, user, item)
    original_dedupe_key = original.dedupe_key

    removed = await client.delete(f"/api/v1/users/me/agenda-selections/{item.id}")
    assert_response(removed, 204)
    cancel_result = await sync(db_session)

    assert cancel_result.cancelled == 1
    cancelled = await reminder_row(db_session, user, item)
    assert cancelled.status == NotificationStatus.CANCELLED
    assert cancelled.dedupe_key == original_dedupe_key

    re_added = await client.put(f"/api/v1/users/me/agenda-selections/{item.id}")
    assert_response(re_added, 201)
    revive_result = await sync(db_session)

    assert revive_result.reminders == 1
    revived = await reminder_row(db_session, user, item)
    assert revived.status == NotificationStatus.SCHEDULED
    assert revived.dedupe_key == original_dedupe_key
    assert revived.send_at == START - LEAD
    assert len(await all_rows(db_session)) == 1


# --- Delivery: idempotency and concurrent claims --------------------------------


async def test_two_deliver_due_calls_with_the_same_now_send_one_email(
    db_session: AsyncSession,
    email_sender: FakeEmailSender,
    web_push_sender: FakeWebPushSender,
) -> None:
    """AC3 on the email path: a retry never sends a duplicate."""
    user, _, item = await plan_scenario(db_session)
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
    assert second.failed == 0
    assert len(email_sender.messages) == 1
    assert email_sender.messages[0].to == user.email
    assert (await reminder_row(db_session, user, item)).status == NotificationStatus.SENT


async def test_concurrent_delivery_claims_send_exactly_once(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """At-most-once: two workers on independent sessions race for one due row.

    The request-scoped `db_session` transaction is invisible to another
    connection, so this test commits its fixtures and removes them in
    `finally`. A local engine with `NullPool` keeps these connections out of
    the process-wide pool. A barrier makes both `lock_due` queries start
    together, so a plain SELECT (no `FOR UPDATE SKIP LOCKED`) would let both
    workers claim the row and send twice.
    """
    original_lock_due = NotificationRepository.lock_due
    barrier = asyncio.Barrier(2)

    async def synchronized_lock_due(
        self: NotificationRepository,
        *,
        now: datetime,
        limit: int,
        types: Sequence[NotificationType],
    ) -> Sequence[ScheduledNotification]:
        await barrier.wait()
        return await original_lock_due(self, now=now, limit=limit, types=types)

    monkeypatch.setattr(NotificationRepository, "lock_due", synchronized_lock_due)

    engine = create_async_engine(get_settings().database_url, poolclass=NullPool)
    sessionmaker = async_sessionmaker(engine, expire_on_commit=False)
    sender = FakeEmailSender()
    push_sender = FakeWebPushSender()
    session_a = sessionmaker()
    session_b = sessionmaker()
    ids: dict[str, UUID] = {}

    try:
        async with sessionmaker() as setup:
            user = await create_user(setup, email=unique_email("race"))
            event = await create_event(setup, slug=f"race-{uuid4().hex[:8]}")
            item = await create_agenda_item(
                setup,
                event,
                start_at=NOW + timedelta(hours=1),
            )
            await create_registration(setup, event, user)
            await create_agenda_selection(setup, user, item)
            await create_scheduled_notification(
                setup,
                user=user,
                send_at=NOW,
                type=NotificationType.SLOT_REMINDER,
                agenda_item_id=item.id,
                event_id=event.id,
                dedupe_key=f"{user.id}:{item.id}:SLOT_REMINDER",
                channel=DeliveryChannel.EMAIL,
            )
            await setup.commit()
            ids = {
                "user": user.id,
                "event": event.id,
                "organizer": event.organizer_id,
                "creator": event.created_by_id,
            }

        async def claim(session: AsyncSession) -> DeliverySummary:
            return await NotificationService(session).deliver_due(
                now=NOW,
                push_sender=push_sender,
                email_sender=sender,
                settings=settings_with_lead(),
            )

        results = await asyncio.wait_for(
            asyncio.gather(claim(session_a), claim(session_b)),
            timeout=20,
        )

        assert sum(result.sent for result in results) == 1
        assert sum(result.failed for result in results) == 0
        assert len(sender.messages) == 1
        assert push_sender.sends == []
        async with sessionmaker() as check:
            row = await check.scalar(
                select(ScheduledNotification).where(
                    ScheduledNotification.user_id == ids["user"],
                    ScheduledNotification.type == NotificationType.SLOT_REMINDER,
                )
            )
            assert row is not None
            assert row.status == NotificationStatus.SENT
    finally:
        for session in (session_a, session_b):
            await session.rollback()
            await session.close()
        if ids:
            async with sessionmaker() as cleanup:
                await cleanup.execute(
                    delete(ScheduledNotification).where(
                        ScheduledNotification.user_id == ids["user"]
                    )
                )
                await cleanup.execute(
                    delete(AgendaSelection).where(AgendaSelection.user_id == ids["user"])
                )
                await cleanup.execute(
                    delete(EventRegistration).where(EventRegistration.event_id == ids["event"])
                )
                await cleanup.execute(delete(AgendaItem).where(AgendaItem.event_id == ids["event"]))
                await cleanup.execute(delete(Event).where(Event.id == ids["event"]))
                await cleanup.execute(
                    delete(OrganizerMembership).where(
                        OrganizerMembership.organizer_id == ids["organizer"]
                    )
                )
                await cleanup.execute(delete(Organizer).where(Organizer.id == ids["organizer"]))
                await cleanup.execute(
                    delete(User).where(User.id.in_([ids["user"], ids["creator"]]))
                )
                await cleanup.commit()
        await engine.dispose()


# --- Push / email matrix --------------------------------------------------------


async def test_push_delivery_does_not_email(
    db_session: AsyncSession,
    email_sender: FakeEmailSender,
    web_push_sender: FakeWebPushSender,
) -> None:
    user, event, item = await plan_scenario(db_session)
    subscription = await create_push_subscription(db_session, user)
    await sync(db_session)

    result = await deliver(
        db_session,
        push_sender=web_push_sender,
        email_sender=email_sender,
    )

    assert result.sent == 1
    assert email_sender.messages == []
    assert len(web_push_sender.sends) == 1
    push = web_push_sender.sends[0]
    assert push["endpoint"] == subscription.endpoint
    payload = json.loads(push["payload"])
    assert payload["tag"] == f"{user.id}:{item.id}:SLOT_REMINDER"
    assert payload["title"] == f"Reminder: {item.title}"
    assert payload["url"].endswith(f"/events/{event.slug}")
    row = await reminder_row(db_session, user, item)
    assert row.status == NotificationStatus.SENT
    assert row.channel == DeliveryChannel.PUSH
    assert row.sent_at == DELIVERY_NOW


async def test_no_subscription_falls_back_to_email(
    db_session: AsyncSession,
    email_sender: FakeEmailSender,
    web_push_sender: FakeWebPushSender,
) -> None:
    """AC4: a user without a push subscription is emailed."""
    user, _, item = await plan_scenario(db_session)
    await sync(db_session)

    result = await deliver(
        db_session,
        push_sender=web_push_sender,
        email_sender=email_sender,
    )

    assert result.sent == 1
    assert web_push_sender.sends == []
    assert [message.to for message in email_sender.messages] == [user.email]
    row = await reminder_row(db_session, user, item)
    assert row.status == NotificationStatus.SENT
    assert row.channel == DeliveryChannel.EMAIL


async def test_push_exception_falls_back_to_email_and_records_email(
    db_session: AsyncSession,
    email_sender: FakeEmailSender,
) -> None:
    user, _, item = await plan_scenario(db_session)
    await create_push_subscription(db_session, user)
    await sync(db_session)
    web_push_sender = FakeWebPushSender()
    web_push_sender.fail = True

    result = await deliver(
        db_session,
        push_sender=web_push_sender,
        email_sender=email_sender,
    )

    assert result.sent == 1
    assert result.failed == 0
    assert len(email_sender.messages) == 1
    row = await reminder_row(db_session, user, item)
    assert row.status == NotificationStatus.SENT
    assert row.channel == DeliveryChannel.EMAIL


async def test_gone_endpoint_is_revoked_and_the_user_is_emailed(
    db_session: AsyncSession,
    email_sender: FakeEmailSender,
    web_push_sender: FakeWebPushSender,
) -> None:
    user, _, item = await plan_scenario(db_session)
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
    assert subscription.revoked_at == DELIVERY_NOW
    assert len(email_sender.messages) == 1
    row = await reminder_row(db_session, user, item)
    assert row.channel == DeliveryChannel.EMAIL


async def test_email_failure_marks_failed_with_an_error_and_does_not_raise(
    db_session: AsyncSession,
    web_push_sender: FakeWebPushSender,
) -> None:
    user, _, item = await plan_scenario(db_session)
    await sync(db_session)
    failing_email = FakeEmailSender(fail=True)

    result = await deliver(
        db_session,
        push_sender=web_push_sender,
        email_sender=failing_email,
    )

    assert result.sent == 0
    assert result.failed == 1
    assert failing_email.messages == []
    row = await reminder_row(db_session, user, item)
    assert row.status == NotificationStatus.FAILED
    assert row.error
    assert "SMTP is down" in row.error
    assert row.sent_at == DELIVERY_NOW


# --- Fan-out isolation ----------------------------------------------------------


async def test_moving_a_slot_notifies_only_users_who_selected_it(
    client: AsyncClient,
    db_session: AsyncSession,
    email_sender: FakeEmailSender,
    web_push_sender: FakeWebPushSender,
) -> None:
    """AC5: an organizer move fans out only to the slot's selectors."""
    organizer_user = await create_user(db_session, email=unique_email("organizer"))
    organizer = await create_organizer(db_session)
    await create_membership(
        db_session,
        organizer,
        organizer_user,
        role=OrganizerRole.OWNER,
    )
    event = await create_event(
        db_session,
        organizer=organizer,
        created_by=organizer_user,
    )
    selector = await create_user(db_session, email=unique_email("selector"))
    bystander = await create_user(db_session, email=unique_email("bystander"))
    await create_registration(db_session, event, selector)
    await create_registration(db_session, event, bystander)
    item = await create_agenda_item(db_session, event, start_at=START)
    await create_agenda_selection(db_session, selector, item)
    await sign_in(client, db_session, organizer_user)

    initial = await sync(db_session)
    assert initial.reminders == 1

    new_start = START + timedelta(hours=2)
    moved = await client.patch(
        f"/api/v1/events/{event.id}/agenda-items/{item.id}",
        json={
            "timeSlot": {
                "startAt": new_start.isoformat(),
                "endAt": (new_start + timedelta(hours=1)).isoformat(),
            }
        },
    )
    assert_response(moved, 200)

    result = await sync(db_session)

    assert result.changes == 1
    changes = [
        row for row in await all_rows(db_session) if row.type == NotificationType.SCHEDULE_CHANGE
    ]
    assert len(changes) == 1
    change = changes[0]
    assert change.user_id == selector.id
    assert change.dedupe_key == f"{selector.id}:{item.id}:SCHEDULE_CHANGE"
    assert change.status == NotificationStatus.SCHEDULED
    assert change.send_at == NOW
    assert all(row.user_id != bystander.id for row in await all_rows(db_session))

    delivery = await deliver(
        db_session,
        now=NOW,
        push_sender=web_push_sender,
        email_sender=email_sender,
    )

    assert delivery.sent == 1
    assert [message.to for message in email_sender.messages] == [selector.email]
    assert web_push_sender.sends == []
    assert (await reminder_row(db_session, selector, item)).send_at == new_start - LEAD


# --- Cancellation, boundary, lead time and stale state --------------------------


async def test_a_cancelled_due_row_is_never_sent(
    db_session: AsyncSession,
    email_sender: FakeEmailSender,
    web_push_sender: FakeWebPushSender,
) -> None:
    """AC6: CANCELLED rows are filtered out before any sender is touched."""
    user, event, item = await plan_scenario(db_session)
    await create_scheduled_notification(
        db_session,
        user=user,
        send_at=NOW - timedelta(minutes=1),
        type=NotificationType.SLOT_REMINDER,
        agenda_item_id=item.id,
        event_id=event.id,
        dedupe_key=f"{user.id}:{item.id}:SLOT_REMINDER",
        status=NotificationStatus.CANCELLED,
        channel=DeliveryChannel.EMAIL,
    )

    result = await deliver(
        db_session,
        now=NOW,
        push_sender=web_push_sender,
        email_sender=email_sender,
    )

    assert result.sent == 0
    assert result.cancelled == 0
    assert email_sender.messages == []
    assert web_push_sender.sends == []


async def test_send_at_exactly_now_is_due_but_one_second_later_is_not(
    db_session: AsyncSession,
    email_sender: FakeEmailSender,
    web_push_sender: FakeWebPushSender,
) -> None:
    user = await create_user(db_session, email=unique_email())
    event = await create_event(db_session)
    await create_registration(db_session, event, user)
    due_item = await create_agenda_item(
        db_session,
        event,
        start_at=NOW + timedelta(hours=1),
        title="Due now",
    )
    later_item = await create_agenda_item(
        db_session,
        event,
        start_at=NOW + timedelta(hours=2),
        title="Due later",
        order=1,
    )
    await create_agenda_selection(db_session, user, due_item)
    await create_agenda_selection(db_session, user, later_item)
    await sync(db_session)

    due_row = await reminder_row(db_session, user, due_item)
    later_row = await reminder_row(db_session, user, later_item)
    due_row.send_at = NOW
    later_row.send_at = NOW + timedelta(seconds=1)
    await db_session.flush()

    result = await deliver(
        db_session,
        now=NOW,
        push_sender=web_push_sender,
        email_sender=email_sender,
    )

    assert result.sent == 1
    assert len(email_sender.messages) == 1
    assert (await reminder_row(db_session, user, due_item)).status == NotificationStatus.SENT
    assert (await reminder_row(db_session, user, later_item)).status == NotificationStatus.SCHEDULED


async def test_reminder_lead_time_and_immediate_clamp(
    db_session: AsyncSession,
) -> None:
    user = await create_user(db_session, email=unique_email())
    event = await create_event(db_session)
    await create_registration(db_session, event, user)
    far_item = await create_agenda_item(
        db_session,
        event,
        start_at=NOW + timedelta(hours=3),
        title="Far away",
    )
    soon_item = await create_agenda_item(
        db_session,
        event,
        start_at=NOW + timedelta(minutes=5),
        title="Starting soon",
        order=1,
    )
    await create_agenda_selection(db_session, user, far_item)
    await create_agenda_selection(db_session, user, soon_item)

    await sync(db_session, now=NOW, lead_minutes=15)

    far = await reminder_row(db_session, user, far_item)
    soon = await reminder_row(db_session, user, soon_item)
    assert far.send_at == NOW + timedelta(hours=3) - timedelta(minutes=15)
    assert soon.send_at == NOW
    assert soon.send_at >= NOW


async def test_a_selection_removed_after_scheduling_is_cancelled_at_delivery(
    client: AsyncClient,
    db_session: AsyncSession,
    email_sender: FakeEmailSender,
    web_push_sender: FakeWebPushSender,
) -> None:
    """The delivery revalidation is the safety net for a missed reconcile tick."""
    user, _, item = await plan_scenario(db_session)
    await create_push_subscription(db_session, user)
    await sign_in(client, db_session, user)
    await sync(db_session)
    row = await reminder_row(db_session, user, item)
    assert row.status == NotificationStatus.SCHEDULED

    removed = await client.delete(f"/api/v1/users/me/agenda-selections/{item.id}")
    assert_response(removed, 204)

    result = await deliver(
        db_session,
        push_sender=web_push_sender,
        email_sender=email_sender,
    )

    assert result.cancelled == 1
    assert result.sent == 0
    assert email_sender.messages == []
    assert web_push_sender.sends == []
    assert (await reminder_row(db_session, user, item)).status == NotificationStatus.CANCELLED


# --- Rendering and empty input --------------------------------------------------


async def test_reminder_email_uses_the_recipient_timezone_and_locale(
    db_session: AsyncSession,
    email_sender: FakeEmailSender,
    web_push_sender: FakeWebPushSender,
) -> None:
    user, _, item = await plan_scenario(
        db_session,
        user_values={"locale": Language.SK, "timezone": "America/New_York"},
    )
    await sync(db_session)

    await deliver(
        db_session,
        push_sender=web_push_sender,
        email_sender=email_sender,
    )

    assert len(email_sender.messages) == 1
    message = email_sender.messages[0]
    assert message.to == user.email
    # 09:00 UTC is 05:00 in New York (EDT) and the event zone is Europe/Berlin.
    assert message.subject == "Pripomienka: Opening keynote"
    assert "Opening keynote sa začína o 05:00." in message.text
    assert "(Europe/Berlin)" in message.text


async def test_delivered_html_escapes_a_hostile_item_title(
    db_session: AsyncSession,
    email_sender: FakeEmailSender,
    web_push_sender: FakeWebPushSender,
) -> None:
    await plan_scenario(db_session, title="<script>alert(1)</script>")
    await sync(db_session)

    await deliver(
        db_session,
        push_sender=web_push_sender,
        email_sender=email_sender,
    )

    assert len(email_sender.messages) == 1
    html = email_sender.messages[0].html
    assert html is not None
    assert "<script>" not in html
    assert "&lt;script&gt;" in html


async def test_sync_and_delivery_without_a_plan_are_noops(
    db_session: AsyncSession,
    email_sender: FakeEmailSender,
    web_push_sender: FakeWebPushSender,
) -> None:
    user = await create_user(db_session, email=unique_email())
    event = await create_event(db_session)
    await create_registration(db_session, event, user)
    await create_agenda_item(db_session, event, start_at=START)

    sync_result = await sync(db_session)
    delivery_result = await deliver(
        db_session,
        push_sender=web_push_sender,
        email_sender=email_sender,
    )

    assert (sync_result.reminders, sync_result.changes, sync_result.cancelled) == (0, 0, 0)
    assert (delivery_result.sent, delivery_result.failed, delivery_result.cancelled) == (0, 0, 0)
    assert await all_rows(db_session) == []
    assert email_sender.messages == []
    assert web_push_sender.sends == []
