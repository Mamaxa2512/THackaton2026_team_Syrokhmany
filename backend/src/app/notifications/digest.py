"""The per-event-day plan digest job.

One digest per user and event day, containing exactly the slots the user
selected for that day. `ScheduledNotification.dedupeKey` makes scheduling and
retries idempotent.
"""

import logging
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy.ext.asyncio import AsyncSession

from app.agenda.schemas import AgendaItemRead
from app.core.config import get_settings
from app.core.email import EmailAttachment, EmailMessage, EmailSender
from app.core.errors import NotFound
from app.events import service as events_service
from app.events.schemas import EventSummary
from app.notifications import repository
from app.notifications.enums import NotificationStatus, NotificationType
from app.notifications.models import ScheduledNotification
from app.notifications.templates import DigestSlot, EmailRecipient, render_day_digest
from app.participation import service as participation_service
from app.participation.calendar import build_plan_calendar
from app.users import service as users_service
from app.users.models import UserStatus

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class DigestSendResult:
    sent: int = 0
    failed: int = 0
    cancelled: int = 0


@dataclass(frozen=True)
class DigestRunResult:
    scheduled: int
    sent: int
    failed: int
    cancelled: int


def _day_bounds(event: EventSummary, day: date) -> tuple[datetime, datetime]:
    zone = ZoneInfo(event.timezone)
    start = datetime.combine(day, time.min, tzinfo=zone)
    return start, start + timedelta(days=1)


def _aware(value: datetime) -> datetime:
    return value if value.tzinfo is not None else value.replace(tzinfo=UTC)


def _dedupe_key(user_id: UUID, event_id: UUID, day: date) -> str:
    return f"{user_id}:{event_id}:{NotificationType.PLAN_DIGEST.value}:{day.isoformat()}"


def _digest_day(params: dict[str, Any]) -> date | None:
    value = params.get("day")
    if not isinstance(value, str):
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


def _to_digest_slot(item: AgendaItemRead) -> DigestSlot:
    return DigestSlot(
        title=item.title,
        start_at=item.time_slot.start_at,
        end_at=item.time_slot.end_at,
        room=item.room.name if item.room is not None else None,
        track=item.track.name if item.track is not None else None,
    )


async def schedule_day_digests(session: AsyncSession, day: date) -> int:
    """Queue one digest for every attendee with selected slots on `day`."""
    scheduled = 0
    events = await events_service.list_events_for_day(session, day)
    for event in events:
        attendees = await participation_service.list_notifiable_attendees(session, event.id)
        if not attendees:
            continue

        day_start, day_end = _day_bounds(event, day)
        for attendee in attendees:
            slots = await participation_service.list_day_plan(
                session,
                user_id=attendee.id,
                event_id=event.id,
                day_start=day_start,
                day_end=day_end,
            )
            if not slots:
                continue

            scheduled += await repository.insert_digest_if_absent(
                session,
                user_id=attendee.id,
                event_id=event.id,
                dedupe_key=_dedupe_key(attendee.id, event.id, day),
                params={"day": day.isoformat()},
                send_at=day_start,
            )

    return scheduled


async def _send_one_digest(
    session: AsyncSession,
    notification: ScheduledNotification,
    sender: EmailSender,
    *,
    now: datetime,
) -> bool:
    """Return True when the digest was sent, False when it was cancelled."""
    params: dict[str, Any] = dict(notification.params or {})
    day = _digest_day(params)
    if notification.event_id is None or day is None:
        notification.status = NotificationStatus.CANCELLED
        return False

    try:
        user = await users_service.get_user(session, notification.user_id)
        event = await events_service.get_published_event_summary(session, notification.event_id)
    except NotFound:
        notification.status = NotificationStatus.CANCELLED
        return False

    if user.status != UserStatus.ACTIVE or not user.notifications_enabled:
        notification.status = NotificationStatus.CANCELLED
        return False

    if not await participation_service.has_active_registration(
        session,
        user_id=user.id,
        event_id=event.id,
    ):
        notification.status = NotificationStatus.CANCELLED
        return False

    day_start, day_end = _day_bounds(event, day)
    items = await participation_service.list_day_plan(
        session,
        user_id=user.id,
        event_id=event.id,
        day_start=day_start,
        day_end=day_end,
    )
    if not items:
        notification.status = NotificationStatus.CANCELLED
        return False

    recipient = EmailRecipient(
        email=user.email,
        name=user.name,
        locale=user.locale,
        timezone=user.timezone,
    )
    content = render_day_digest(
        recipient,
        event,
        day,
        [_to_digest_slot(item) for item in items],
        app_url=get_settings().app_url,
    )
    calendar = build_plan_calendar(
        event,
        items,
        app_url=get_settings().app_url,
        now=now,
    )
    await sender.send(
        EmailMessage(
            to=recipient.email,
            subject=content.subject,
            text=content.text_body,
            html=content.html_body,
            attachments=(
                EmailAttachment(
                    filename=f"plan-{event.slug}.ics",
                    content=calendar,
                    mime_type="text/calendar",
                ),
            ),
        )
    )
    notification.status = NotificationStatus.SENT
    notification.sent_at = now
    return True


async def send_due_digests(
    session: AsyncSession,
    sender: EmailSender,
    *,
    now: datetime,
    day: date | None = None,
) -> DigestSendResult:
    """Send queued digests that are due now. Failed rows are not retried."""
    current = _aware(now)
    notifications = await repository.list_due_digests(session, now=current)

    sent = failed = cancelled = 0
    for notification in notifications:
        if day is not None:
            params: dict[str, Any] = dict(notification.params or {})
            if _digest_day(params) != day:
                continue
        try:
            delivered = await _send_one_digest(session, notification, sender, now=current)
        except Exception as exc:  # noqa: BLE001 - delivery failures must not stop the batch
            notification.status = NotificationStatus.FAILED
            notification.error = str(exc)[:1000]
            failed += 1
            logger.exception(
                "digest delivery failed",
                extra={
                    "notification_id": str(notification.id),
                    "user_id": str(notification.user_id),
                    "event_id": str(notification.event_id),
                },
            )
            continue

        if delivered:
            sent += 1
        else:
            cancelled += 1

    return DigestSendResult(sent=sent, failed=failed, cancelled=cancelled)


async def run_digest_job(
    session: AsyncSession,
    sender: EmailSender,
    *,
    day: date,
    now: datetime | None = None,
) -> DigestRunResult:
    """Schedule and send the digest for one event day."""
    current = _aware(now or datetime.now(UTC))
    scheduled = await schedule_day_digests(session, day)
    result = await send_due_digests(session, sender, now=current, day=day)
    return DigestRunResult(
        scheduled=scheduled,
        sent=result.sent,
        failed=result.failed,
        cancelled=result.cancelled,
    )
