from datetime import UTC, date, datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agenda.models import AgendaItem
from app.core.enums import Language
from app.events.enums import EventStatus
from app.events.models import Event
from app.notifications.digest import DigestService
from app.notifications.enums import NotificationStatus
from app.notifications.models import ScheduledNotification
from app.participation.enums import RegistrationStatus
from app.participation.models import EventRegistration
from app.users.models import User
from tests.factories import (
    EVENT_START,
    create_agenda_item,
    create_agenda_selection,
    create_event,
    create_registration,
    create_user,
)
from tests.support import FakeEmailSender

DIGEST_DAY = date(2026, 5, 1)
DIGEST_NOW = datetime(2026, 5, 1, 8, 0, tzinfo=UTC)


async def _prepare_day(
    session: AsyncSession,
    *,
    locale: Language = Language.EN,
    timezone: str = "Europe/Berlin",
    notifications_enabled: bool = True,
) -> tuple[User, Event, AgendaItem, AgendaItem, EventRegistration]:
    user = await create_user(
        session,
        locale=locale,
        timezone=timezone,
        notifications_enabled=notifications_enabled,
    )
    event = await create_event(session, timezone="Europe/Berlin")
    registration = await create_registration(session, event, user)
    selected = await create_agenda_item(session, event, title="Opening keynote")
    next_day = await create_agenda_item(
        session,
        event,
        title="Next day workshop",
        start_at=datetime(2026, 5, 2, 9, 0, tzinfo=UTC),
        order=1,
    )
    await create_agenda_selection(session, user, selected)
    await create_agenda_selection(session, user, next_day)
    return user, event, selected, next_day, registration


async def test_digest_contains_exactly_the_selected_slots_for_the_day(
    db_session: AsyncSession,
    email_sender: FakeEmailSender,
) -> None:
    _, event, selected, next_day, _ = await _prepare_day(db_session)
    unselected = await create_agenda_item(
        db_session,
        event,
        title="Unselected same day",
        start_at=datetime(2026, 5, 1, 13, 0, tzinfo=UTC),
        order=2,
    )

    result = await DigestService(db_session).run_digest_job(
        email_sender, day=DIGEST_DAY, now=DIGEST_NOW
    )

    assert result.scheduled == 1
    assert result.sent == 1
    assert len(email_sender.messages) == 1
    message = email_sender.messages[0]
    assert selected.title in message.text
    assert next_day.title not in message.text
    assert unselected.title not in message.text
    assert len(message.attachments) == 1
    assert selected.title.encode() in message.attachments[0].content
    assert next_day.title.encode() not in message.attachments[0].content
    assert unselected.title.encode() not in message.attachments[0].content


async def test_digest_times_are_rendered_in_the_user_timezone(
    db_session: AsyncSession,
    email_sender: FakeEmailSender,
) -> None:
    await _prepare_day(db_session, timezone="America/New_York")

    await DigestService(db_session).run_digest_job(email_sender, day=DIGEST_DAY, now=DIGEST_NOW)

    assert "05:00–06:00" in email_sender.messages[0].text
    assert "America/New_York" in email_sender.messages[0].text


async def test_digest_is_locale_aware(
    db_session: AsyncSession,
    email_sender: FakeEmailSender,
) -> None:
    await _prepare_day(db_session, locale=Language.SK)

    await DigestService(db_session).run_digest_job(email_sender, day=DIGEST_DAY, now=DIGEST_NOW)

    assert email_sender.messages[0].subject.startswith("Váš plán")


async def test_digest_dedupe_key_is_stable(
    db_session: AsyncSession,
) -> None:
    user, event, _, _, _ = await _prepare_day(db_session)

    assert await DigestService(db_session).schedule_day_digests(DIGEST_DAY) == 1
    notification = await db_session.scalar(select(ScheduledNotification))
    assert notification is not None
    assert notification.dedupe_key == (f"{user.id}:{event.id}:PLAN_DIGEST:{DIGEST_DAY.isoformat()}")
    assert notification.params == {"day": DIGEST_DAY.isoformat()}
    assert notification.status == NotificationStatus.SCHEDULED


async def test_digest_is_not_duplicated_on_rerun(
    db_session: AsyncSession,
    email_sender: FakeEmailSender,
) -> None:
    await _prepare_day(db_session)

    first = await DigestService(db_session).run_digest_job(
        email_sender, day=DIGEST_DAY, now=DIGEST_NOW
    )
    second = await DigestService(db_session).run_digest_job(
        email_sender, day=DIGEST_DAY, now=DIGEST_NOW
    )

    assert first.scheduled == 1
    assert first.sent == 1
    assert second.scheduled == 0
    assert second.sent == 0
    assert len(email_sender.messages) == 1
    count = await db_session.scalar(select(func.count()).select_from(ScheduledNotification))
    assert count == 1


async def test_digest_respects_notifications_enabled(
    db_session: AsyncSession,
    email_sender: FakeEmailSender,
) -> None:
    await _prepare_day(db_session, notifications_enabled=False)

    result = await DigestService(db_session).run_digest_job(
        email_sender, day=DIGEST_DAY, now=DIGEST_NOW
    )

    assert result.scheduled == 0
    assert result.sent == 0
    assert email_sender.messages == []


async def test_digest_is_cancelled_when_the_event_is_cancelled(
    db_session: AsyncSession,
    email_sender: FakeEmailSender,
) -> None:
    _, event, _, _, _ = await _prepare_day(db_session)
    assert await DigestService(db_session).schedule_day_digests(DIGEST_DAY) == 1
    event.status = EventStatus.CANCELLED
    await db_session.flush()

    result = await DigestService(db_session).send_due_digests(
        email_sender, now=DIGEST_NOW, day=DIGEST_DAY
    )

    assert result.cancelled == 1
    assert email_sender.messages == []
    notification = await db_session.scalar(select(ScheduledNotification))
    assert notification is not None
    assert notification.status == NotificationStatus.CANCELLED


async def test_digest_is_cancelled_when_registration_is_cancelled(
    db_session: AsyncSession,
    email_sender: FakeEmailSender,
) -> None:
    _, _, _, _, registration = await _prepare_day(db_session)
    assert await DigestService(db_session).schedule_day_digests(DIGEST_DAY) == 1
    registration.status = RegistrationStatus.CANCELLED
    await db_session.flush()

    result = await DigestService(db_session).send_due_digests(
        email_sender, now=DIGEST_NOW, day=DIGEST_DAY
    )

    assert result.cancelled == 1
    assert email_sender.messages == []


async def test_digest_does_not_send_when_no_slot_is_selected_that_day(
    db_session: AsyncSession,
    email_sender: FakeEmailSender,
) -> None:
    user = await create_user(db_session)
    event = await create_event(db_session)
    await create_registration(db_session, event, user)
    await create_agenda_item(
        db_session,
        event,
        title="Only tomorrow",
        start_at=datetime(2026, 5, 2, 9, 0, tzinfo=UTC),
    )

    result = await DigestService(db_session).run_digest_job(
        email_sender, day=DIGEST_DAY, now=DIGEST_NOW
    )

    assert result.scheduled == 0
    assert result.sent == 0
    assert email_sender.messages == []


async def test_digest_uses_the_user_timezone(
    db_session: AsyncSession,
    email_sender: FakeEmailSender,
) -> None:
    user = await create_user(db_session, timezone="Pacific/Auckland")
    event = await create_event(db_session, start_at=EVENT_START)
    await create_registration(db_session, event, user)
    item = await create_agenda_item(db_session, event, title="Late session")
    await create_agenda_selection(db_session, user, item)

    result = await DigestService(db_session).run_digest_job(
        email_sender, day=DIGEST_DAY, now=DIGEST_NOW
    )

    assert result.sent == 1
    assert "21:00–22:00" in email_sender.messages[0].text
