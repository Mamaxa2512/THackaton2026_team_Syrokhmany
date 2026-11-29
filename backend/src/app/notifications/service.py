"""Plan reminders: reconcile the personal plan and deliver due notifications.

The scheduler owns the notification rows for the personal plan. Participation
and agenda never import this domain; instead every tick derives the rows from
the current plan state. A selection added or removed therefore takes effect on
the next tick (at most one interval, 60 seconds), and delivery revalidates the
plan so a stale row is cancelled instead of sent.
"""

import json
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.agenda.enums import SessionStatus
from app.agenda.schemas import AgendaItemRead
from app.agenda.service import AgendaService
from app.core.config import Settings
from app.core.email import EmailMessage, EmailSender
from app.core.errors import NotFound
from app.core.webpush import WebPushSender
from app.events.enums import EventStatus
from app.events.service import EventService
from app.notifications.enums import DeliveryChannel, NotificationStatus, NotificationType
from app.notifications.models import ScheduledNotification
from app.notifications.repository import NotificationRepository
from app.notifications.templates import (
    EmailRecipient,
    render_schedule_change,
    render_schedule_change_push,
    render_slot_reminder,
    render_slot_reminder_push,
)
from app.notifications.updates_repository import EventUpdateRepository
from app.participation.service import ParticipationService
from app.users.service import PushTarget, UserService

logger = logging.getLogger(__name__)

PLAN_TYPES = (NotificationType.SLOT_REMINDER, NotificationType.SCHEDULE_CHANGE)


@dataclass(frozen=True)
class SyncSummary:
    reminders: int = 0
    changes: int = 0
    cancelled: int = 0


@dataclass(frozen=True)
class DeliverySummary:
    sent: int = 0
    failed: int = 0
    cancelled: int = 0


@dataclass(frozen=True)
class Delivery:
    notification_id: UUID
    user_id: UUID
    email: EmailMessage
    push_payload: str
    push_targets: tuple[PushTarget, ...]
    preferred_channel: DeliveryChannel


class NotificationService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._repository = NotificationRepository(session)
        self._updates = EventUpdateRepository(session)
        self._agenda = AgendaService(session)
        self._events = EventService(session)
        self._participation = ParticipationService(session)
        self._users = UserService(session)

    @asynccontextmanager
    async def _transaction(self) -> AsyncIterator[None]:
        """Own a transaction; a savepoint when the caller already has one.

        The worker calls this service on a fresh session, so claims and the
        fallback updates each commit a real transaction. Tests (and any other
        embedding) run inside the session's transaction; there the same unit
        of work becomes a savepoint without changing the commit ordering.
        """
        if self._session.in_transaction():
            async with self._session.begin_nested():
                yield
        else:
            async with self._session.begin():
                yield

    @staticmethod
    def _aware(value: datetime) -> datetime:
        return value if value.tzinfo is not None else value.replace(tzinfo=UTC)

    @staticmethod
    def _snapshot(item: AgendaItemRead) -> dict[str, Any]:
        return {
            "eventId": str(item.event_id),
            "title": item.title,
            "startAt": item.time_slot.start_at.isoformat(),
            "endAt": item.time_slot.end_at.isoformat(),
            "timezone": item.time_slot.timezone,
            "room": item.room.name if item.room is not None else None,
            "track": item.track.name if item.track is not None else None,
        }

    @staticmethod
    def _reminder_send_at(
        item: AgendaItemRead,
        now: datetime,
        settings: Settings,
    ) -> datetime:
        return max(
            now,
            item.time_slot.start_at - timedelta(minutes=settings.reminder_lead_minutes),
        )

    @staticmethod
    def _dedupe_key(user_id: UUID, agenda_item_id: UUID, type_: NotificationType) -> str:
        return f"{user_id}:{agenda_item_id}:{type_.value}"

    @staticmethod
    def _eligible(
        user_id: UUID,
        item: AgendaItemRead | None,
        *,
        notifiable: set[UUID],
        registrations: set[tuple[UUID, UUID]],
        published: set[UUID],
        now: datetime,
    ) -> bool:
        """The same plan/registration/event checks that delivery revalidates."""
        return (
            user_id in notifiable
            and item is not None
            and item.status != SessionStatus.CANCELLED
            and item.time_slot.start_at > now
            and (user_id, item.event_id) in registrations
            and item.event_id in published
        )

    async def sync_plan_notifications(
        self,
        *,
        now: datetime,
        settings: Settings,
    ) -> SyncSummary:
        """Reconcile reminder and change rows with the current personal plan.

        The scheduler derives state instead of hooking the write path, so a
        selection added or removed takes effect on the next tick (at most one
        interval, 60 seconds). Delivery revalidates every row against the
        database, so a stale row is cancelled and never sent.
        """
        current = self._aware(now)
        pairs = await self._participation.list_plan_selection_pairs()
        tracked = await self._repository.list_tracked_reminders()

        item_ids = {agenda_item_id for _, agenda_item_id in pairs}
        item_ids.update(row.agenda_item_id for row in tracked if row.agenda_item_id is not None)
        items = {item.id: item for item in await self._agenda.list_items_by_ids(list(item_ids))}

        summaries = await self._events.list_event_summaries(
            list({item.event_id for item in items.values()})
        )
        published = {
            event_id
            for event_id, summary in summaries.items()
            if summary.status == EventStatus.PUBLISHED
        }
        registrations = await self._participation.list_active_registration_pairs()

        user_ids = list(
            dict.fromkeys([user_id for user_id, _ in pairs] + [row.user_id for row in tracked])
        )
        notifiable = {user.id for user in await self._users.list_notifiable_users(user_ids)}

        existing = {
            (row.user_id, row.agenda_item_id): row
            for row in tracked
            if row.agenda_item_id is not None
        }
        previous_params = {row.id: dict(row.params or {}) for row in tracked}
        pair_set = set(pairs)

        reminders = changes = cancelled = 0

        for user_id, agenda_item_id in pairs:
            item = items.get(agenda_item_id)
            if item is None or not self._eligible(
                user_id,
                item,
                notifiable=notifiable,
                registrations=registrations,
                published=published,
                now=current,
            ):
                continue

            send_at = self._reminder_send_at(item, current, settings)
            params = self._snapshot(item)
            row = existing.get((user_id, agenda_item_id))
            if row is None:
                # No live row: insert, or revive a CANCELLED row, in one shot.
                await self._repository.upsert_notification(
                    user_id=user_id,
                    event_id=item.event_id,
                    agenda_item_id=agenda_item_id,
                    type_=NotificationType.SLOT_REMINDER,
                    dedupe_key=self._dedupe_key(
                        user_id,
                        agenda_item_id,
                        NotificationType.SLOT_REMINDER,
                    ),
                    params=params,
                    send_at=send_at,
                    channel=DeliveryChannel.PUSH,
                    reset_sent=False,
                )
                reminders += 1
                continue

            if row.status == NotificationStatus.SCHEDULED:
                if row.send_at != send_at or row.params != params:
                    row.send_at = send_at
                    row.params = params
                    row.event_id = item.event_id
                    row.channel = DeliveryChannel.PUSH
                    reminders += 1
            elif row.params != params:
                # A SENT or FAILED reminder is never re-sent; keep status and sent_at.
                row.params = params
                reminders += 1

        for row in tracked:
            if row.agenda_item_id is None:
                if row.status != NotificationStatus.SENT:
                    row.status = NotificationStatus.CANCELLED
                    cancelled += 1
                continue

            item = items.get(row.agenda_item_id)
            if item is None or not self._eligible(
                row.user_id,
                item,
                notifiable=notifiable,
                registrations=registrations,
                published=published,
                now=current,
            ):
                # An ineligible row is cancelled and never fans out a change.
                if row.status != NotificationStatus.SENT:
                    row.status = NotificationStatus.CANCELLED
                    cancelled += 1
                continue

            if (row.user_id, row.agenda_item_id) not in pair_set:
                # A removed selection must never fan out a change notice.
                if row.status != NotificationStatus.SENT:
                    row.status = NotificationStatus.CANCELLED
                    cancelled += 1
                continue

            params = self._snapshot(item)
            if previous_params.get(row.id, {}) != params:
                await self._repository.upsert_notification(
                    user_id=row.user_id,
                    event_id=item.event_id,
                    agenda_item_id=item.id,
                    type_=NotificationType.SCHEDULE_CHANGE,
                    dedupe_key=self._dedupe_key(
                        row.user_id,
                        item.id,
                        NotificationType.SCHEDULE_CHANGE,
                    ),
                    params=params,
                    send_at=current,
                    channel=DeliveryChannel.PUSH,
                    reset_sent=True,
                )
                changes += 1
                row.params = params
                row.event_id = item.event_id
                if row.status == NotificationStatus.SCHEDULED:
                    row.send_at = self._reminder_send_at(item, current, settings)

        await self._session.flush()
        return SyncSummary(reminders=reminders, changes=changes, cancelled=cancelled)

    async def _prepare(
        self,
        row: ScheduledNotification,
        now: datetime,
        settings: Settings,
    ) -> Delivery | None:
        """Revalidate one claimed row and render it, or None to cancel it."""
        if row.type not in PLAN_TYPES:
            return None

        try:
            user = await self._users.get_user(row.user_id)
        except NotFound:
            return None
        if not user.can_receive_notifications:
            return None

        if row.agenda_item_id is None:
            return None
        items = await self._agenda.list_items_by_ids([row.agenda_item_id])
        if not items:
            return None
        item = items[0]
        if item.status == SessionStatus.CANCELLED:
            return None
        if row.type == NotificationType.SLOT_REMINDER and item.time_slot.start_at <= now:
            return None
        if not await self._participation.has_selection(
            user_id=row.user_id,
            agenda_item_id=row.agenda_item_id,
        ):
            return None
        try:
            event = await self._events.get_published_event_summary(item.event_id)
        except NotFound:
            return None
        preferences = await self._updates.get_preferences(event.id, user.id)
        if preferences is not None:
            if (row.type == NotificationType.SLOT_REMINDER and not preferences.reminders) or (
                row.type == NotificationType.SCHEDULE_CHANGE and not preferences.schedule_changes
            ):
                return None
        if not await self._participation.has_active_registration(
            user_id=row.user_id,
            event_id=event.id,
        ):
            return None

        recipient = EmailRecipient.from_user(user)
        if row.type == NotificationType.SLOT_REMINDER:
            content = render_slot_reminder(
                recipient,
                event,
                item,
                app_url=settings.app_url,
            )
            push_title, push_body = render_slot_reminder_push(recipient, event, item)
        else:
            content = render_schedule_change(
                recipient,
                event,
                item,
                app_url=settings.app_url,
            )
            push_title, push_body = render_schedule_change_push(recipient, event, item)

        url = f"{settings.app_url.rstrip('/')}/events/{event.slug}"
        payload = json.dumps(
            {
                "title": push_title,
                "body": push_body,
                "url": url,
                "tag": row.dedupe_key,
            }
        )
        targets = await self._users.list_active_push_targets(user.id)
        return Delivery(
            notification_id=row.id,
            user_id=user.id,
            email=EmailMessage(
                to=user.email,
                subject=content.subject,
                text=content.text_body,
                html=content.html_body,
            ),
            push_payload=payload,
            push_targets=tuple(targets),
            preferred_channel=(DeliveryChannel.PUSH if targets else DeliveryChannel.EMAIL),
        )

    async def deliver_due(
        self,
        *,
        now: datetime,
        push_sender: WebPushSender,
        email_sender: EmailSender,
        settings: Settings,
        batch_size: int = 50,
    ) -> DeliverySummary:
        """Claim and deliver due plan notifications; this owns its transactions.

        The caller must not wrap this method in `session.begin()`. Each claim
        commits the rows as SENT before any external call, so a retry can never
        produce a duplicate send. A failed external call marks the row FAILED
        and it is not retried. Must be called on a session without an open
        transaction; when embedded (tests) the claim is a savepoint and
        durability depends on the outer commit.
        """
        current = self._aware(now)
        sent = failed = cancelled = 0

        while True:
            deliveries: list[Delivery] = []
            async with self._transaction():
                rows = await self._repository.lock_due(
                    now=current,
                    limit=batch_size,
                    types=PLAN_TYPES,
                )
                for row in rows:
                    try:
                        async with self._session.begin_nested():
                            delivery = await self._prepare(row, current, settings)
                    except Exception as exc:  # noqa: BLE001 - one row must not sink the batch
                        logger.warning(
                            "plan notification preparation failed",
                            extra={"notification_id": str(row.id)},
                        )
                        row.status = NotificationStatus.FAILED
                        row.error = str(exc)[:1000]
                        failed += 1
                        continue
                    if delivery is None:
                        row.status = NotificationStatus.CANCELLED
                        cancelled += 1
                        continue
                    row.status = NotificationStatus.SENT
                    row.sent_at = current
                    row.channel = delivery.preferred_channel
                    deliveries.append(delivery)

            for delivery in deliveries:
                try:
                    delivered = await self._deliver(
                        delivery,
                        push_sender=push_sender,
                        email_sender=email_sender,
                        now=current,
                    )
                except Exception:  # noqa: BLE001 - one delivery must not sink the batch
                    logger.warning(
                        "plan notification delivery failed",
                        extra={"notification_id": str(delivery.notification_id)},
                    )
                    failed += 1
                    continue
                if delivered:
                    sent += 1
                else:
                    failed += 1

            if len(rows) < batch_size:
                break

        return DeliverySummary(sent=sent, failed=failed, cancelled=cancelled)

    async def _deliver(
        self,
        delivery: Delivery,
        *,
        push_sender: WebPushSender,
        email_sender: EmailSender,
        now: datetime,
    ) -> bool:
        """Send one prepared delivery; return False when it must be marked failed."""
        push_delivered = False
        gone_target_ids: list[UUID] = []
        for target in delivery.push_targets:
            try:
                result = await push_sender.send(
                    endpoint=target.endpoint,
                    p256dh=target.p256dh,
                    auth=target.auth,
                    payload=delivery.push_payload,
                )
            except Exception:  # noqa: BLE001 - one target must not stop the fallback
                logger.warning(
                    "web push delivery failed",
                    extra={"notification_id": str(delivery.notification_id)},
                )
                continue
            if result.gone:
                gone_target_ids.append(target.id)
            if result.delivered:
                push_delivered = True

        if gone_target_ids:
            try:
                async with self._transaction():
                    for subscription_id in gone_target_ids:
                        try:
                            await self._users.revoke_push_target(
                                user_id=delivery.user_id,
                                subscription_id=subscription_id,
                                now=now,
                            )
                        except Exception:  # noqa: BLE001 - revocation is best effort
                            logger.warning(
                                "could not revoke a gone push target",
                                extra={"notification_id": str(delivery.notification_id)},
                            )
            except Exception:  # noqa: BLE001 - revocation is best effort
                logger.warning(
                    "could not revoke gone push targets",
                    extra={"notification_id": str(delivery.notification_id)},
                )

        if push_delivered:
            return True

        try:
            await email_sender.send(delivery.email)
        except Exception as exc:  # noqa: BLE001 - delivery failures are recorded
            logger.warning(
                "plan notification email failed",
                extra={"notification_id": str(delivery.notification_id)},
            )
            try:
                async with self._transaction():
                    await self._repository.mark_failed(
                        delivery.notification_id,
                        error=str(exc)[:1000],
                    )
            except Exception:  # noqa: BLE001 - recording the failure is best effort
                logger.warning(
                    "could not mark a plan notification failed",
                    extra={"notification_id": str(delivery.notification_id)},
                )
            return False

        if delivery.preferred_channel == DeliveryChannel.PUSH:
            try:
                async with self._transaction():
                    await self._repository.set_channel(
                        delivery.notification_id,
                        DeliveryChannel.EMAIL,
                    )
            except Exception:  # noqa: BLE001 - channel bookkeeping is best effort
                logger.warning(
                    "could not record the plan notification channel",
                    extra={"notification_id": str(delivery.notification_id)},
                )
        return True
