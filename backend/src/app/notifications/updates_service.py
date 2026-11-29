"""Use cases for public event updates, preferences and organizer broadcasts."""

import json
import logging
from collections.abc import AsyncIterator, Sequence
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.agenda.service import AgendaService
from app.core.config import Settings
from app.core.email import EmailMessage, EmailSender
from app.core.errors import NotFound, Validation
from app.core.webpush import WebPushSender
from app.events.enums import EventStatus
from app.events.schemas import EventSummary
from app.events.service import EventService
from app.notifications.enums import (
    BroadcastDeliveryStatus,
    DeliveryChannel,
    EventUpdateAudience,
    EventUpdateChannel,
)
from app.notifications.models import EventBroadcastDelivery, EventUpdate
from app.notifications.schemas import (
    EventBroadcastAccepted,
    EventBroadcastWrite,
    EventUpdateList,
    EventUpdatePreferencesRead,
    EventUpdatePreferencesUpdate,
    EventUpdateRead,
)
from app.notifications.templates import (
    EmailRecipient,
    render_event_broadcast,
    render_event_broadcast_push,
)
from app.notifications.updates_repository import EventUpdateRepository
from app.participation.service import ParticipationService
from app.users.schemas import UserRead
from app.users.service import PushTarget, UserService

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class BroadcastDelivery:
    id: UUID
    user_id: UUID
    channel: DeliveryChannel
    email: EmailMessage | None = None
    push_payload: str | None = None
    push_targets: tuple[PushTarget, ...] = ()


@dataclass(frozen=True)
class BroadcastDeliverySummary:
    sent: int = 0
    failed: int = 0
    cancelled: int = 0


class EventUpdateService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._repository = EventUpdateRepository(session)
        self._agenda = AgendaService(session)
        self._events = EventService(session)
        self._participation = ParticipationService(session)
        self._users = UserService(session)

    @asynccontextmanager
    async def _transaction(self) -> AsyncIterator[None]:
        if self._session.in_transaction():
            async with self._session.begin_nested():
                yield
        else:
            async with self._session.begin():
                yield

    async def _published_event(self, event_id: UUID) -> EventSummary:
        event = await self._events.get_event_summary(event_id)
        if event.status != EventStatus.PUBLISHED:
            raise NotFound("Event not found", code="event_not_found")
        return event

    async def list_updates(
        self,
        event_id: UUID,
        *,
        limit: int,
        offset: int,
    ) -> EventUpdateList:
        await self._published_event(event_id)
        items, total = await self._repository.list_updates(
            event_id,
            limit=limit,
            offset=offset,
        )
        return EventUpdateList(
            items=[
                EventUpdateRead(
                    id=item.id,
                    event_id=item.event_id,
                    channel=item.channel,
                    title=item.title,
                    body=item.body,
                    sent_at=item.created_at,
                )
                for item in items
            ],
            total=total,
            limit=limit,
            offset=offset,
        )

    async def get_preferences(
        self,
        event_id: UUID,
        user: UserRead,
    ) -> EventUpdatePreferencesRead:
        await self._published_event(event_id)
        preferences = await self._repository.get_preferences(event_id, user.id)
        if preferences is None:
            return EventUpdatePreferencesRead(event_id=event_id)
        return EventUpdatePreferencesRead.model_validate(preferences)

    async def update_preferences(
        self,
        event_id: UUID,
        user: UserRead,
        payload: EventUpdatePreferencesUpdate,
    ) -> EventUpdatePreferencesRead:
        await self._published_event(event_id)
        updates = payload.model_dump(exclude_unset=True)
        if any(value is None for value in updates.values()):
            raise Validation("Notification preferences cannot be null")

        preferences = await self._repository.ensure_preferences(event_id, user.id)
        for field, value in updates.items():
            setattr(preferences, field, value)
        await self._session.flush()
        return EventUpdatePreferencesRead.model_validate(preferences)

    async def create_broadcast(
        self,
        event_id: UUID,
        user: UserRead,
        payload: EventBroadcastWrite,
        *,
        now: datetime,
    ) -> EventBroadcastAccepted:
        await self._published_event(event_id)
        await self._events.require_event_access(event_id, user)

        attendees = await self._participation.list_notifiable_attendees(event_id)
        if payload.audience == EventUpdateAudience.SESSION_PLANS:
            agenda_item_ids = await self._agenda.list_public_agenda_item_ids(event_id)
            plan_user_ids = set(
                await self._participation.list_user_ids_with_selections(agenda_item_ids)
            )
            attendees = [attendee for attendee in attendees if attendee.id in plan_user_ids]

        user_ids = [attendee.id for attendee in attendees]
        preferences = await self._repository.get_preferences_for_users(event_id, user_ids)
        recipients = [
            attendee
            for attendee in attendees
            if preferences.get(attendee.id) is None or preferences[attendee.id].announcements
        ]

        update = EventUpdate(
            event_id=event_id,
            sender_id=user.id,
            audience=payload.audience,
            channel=EventUpdateChannel.ANNOUNCEMENT,
            title="Announcement",
            body=payload.body,
            created_at=now,
        )
        await self._repository.add_update(update)

        deliveries = [
            EventBroadcastDelivery(
                event_update_id=update.id,
                user_id=recipient.id,
                channel=channel,
                status=BroadcastDeliveryStatus.QUEUED,
                created_at=now,
            )
            for recipient in recipients
            for channel, enabled in (
                (DeliveryChannel.EMAIL, payload.send_email),
                (DeliveryChannel.PUSH, payload.send_web_push),
            )
            if enabled
        ]
        await self._repository.add_deliveries(deliveries)
        return EventBroadcastAccepted(
            id=update.id,
            event_id=event_id,
            channel=update.channel,
            title=update.title,
            body=update.body,
            sent_at=now,
            recipient_count=len(recipients),
        )

    async def _prepare_delivery(
        self,
        delivery: EventBroadcastDelivery,
        *,
        settings: Settings,
        users: dict[UUID, UserRead],
        updates: dict[UUID, EventUpdate],
        event_cache: dict[UUID, EventSummary | None],
        registered_attendees_cache: dict[UUID, set[UUID]],
        plan_users_cache: dict[UUID, set[UUID]],
    ) -> BroadcastDelivery | None:
        user = users.get(delivery.user_id)
        update = updates.get(delivery.event_update_id)
        if user is None or update is None:
            return None

        if update.event_id not in event_cache:
            try:
                event_cache[update.event_id] = await self._events.get_published_event_summary(
                    update.event_id
                )
            except NotFound:
                event_cache[update.event_id] = None
        event = event_cache[update.event_id]
        if event is None:
            return None

        if event.id not in registered_attendees_cache:
            registered_attendees_cache[event.id] = {
                attendee.id
                for attendee in await self._participation.list_notifiable_attendees(event.id)
            }
        if user.id not in registered_attendees_cache[event.id]:
            return None

        if update.audience == EventUpdateAudience.SESSION_PLANS:
            if event.id not in plan_users_cache:
                agenda_item_ids = await self._agenda.list_public_agenda_item_ids(event.id)
                plan_users_cache[event.id] = set(
                    await self._participation.list_user_ids_with_selections(agenda_item_ids)
                )
            if user.id not in plan_users_cache[event.id]:
                return None

        preferences = await self._repository.get_preferences(
            update.event_id,
            user.id,
        )
        if preferences is not None and not preferences.announcements:
            return None

        if delivery.channel == DeliveryChannel.EMAIL:
            content = render_event_broadcast(
                EmailRecipient.from_user(user),
                event,
                update.body,
                app_url=settings.app_url,
            )
            return BroadcastDelivery(
                id=delivery.id,
                user_id=user.id,
                channel=delivery.channel,
                email=EmailMessage(
                    to=user.email,
                    subject=content.subject,
                    text=content.text_body,
                    html=content.html_body,
                ),
            )

        targets = tuple(await self._users.list_active_push_targets(user.id))
        if not targets:
            return None
        push_title, push_body = render_event_broadcast_push(event, update.body)
        payload = json.dumps(
            {
                "title": push_title,
                "body": push_body,
                "url": f"{settings.app_url.rstrip('/')}/events/{event.slug}",
                "tag": str(update.id),
            }
        )
        return BroadcastDelivery(
            id=delivery.id,
            user_id=user.id,
            channel=delivery.channel,
            push_payload=payload,
            push_targets=targets,
        )

    async def deliver_queued(
        self,
        *,
        now: datetime,
        settings: Settings,
        email_sender: EmailSender,
        push_sender: WebPushSender,
        batch_size: int = 50,
    ) -> BroadcastDeliverySummary:
        """Claim queued deliveries before sending so worker reruns cannot duplicate them."""
        current = now if now.tzinfo is not None else now.replace(tzinfo=UTC)
        sent = failed = cancelled = 0

        while True:
            deliveries: list[BroadcastDelivery] = []
            claimed_rows: Sequence[EventBroadcastDelivery] = ()
            async with self._transaction():
                rows = await self._repository.lock_queued_deliveries(limit=batch_size)
                claimed_rows = rows
                user_ids = list(dict.fromkeys(row.user_id for row in rows))
                users = {
                    item.id: item for item in await self._users.list_notifiable_users(user_ids)
                }
                update_ids = list(dict.fromkeys(row.event_update_id for row in rows))
                updates = {
                    update_id: update
                    for update_id in update_ids
                    if (update := await self._repository.get_update(update_id)) is not None
                }
                event_cache: dict[UUID, EventSummary | None] = {}
                registered_attendees_cache: dict[UUID, set[UUID]] = {}
                plan_users_cache: dict[UUID, set[UUID]] = {}

                for row in rows:
                    try:
                        async with self._session.begin_nested():
                            prepared = await self._prepare_delivery(
                                row,
                                settings=settings,
                                users=users,
                                updates=updates,
                                event_cache=event_cache,
                                registered_attendees_cache=registered_attendees_cache,
                                plan_users_cache=plan_users_cache,
                            )
                    except Exception as exc:
                        logger.warning(
                            "event broadcast preparation failed",
                            extra={"delivery_id": str(row.id)},
                        )
                        row.status = BroadcastDeliveryStatus.FAILED
                        row.error = str(exc)[:1000]
                        failed += 1
                        continue

                    if prepared is None:
                        row.status = BroadcastDeliveryStatus.CANCELLED
                        cancelled += 1
                        continue

                    row.status = BroadcastDeliveryStatus.SENT
                    row.sent_at = current
                    deliveries.append(prepared)

            for delivery in deliveries:
                try:
                    delivered = await self._deliver(
                        delivery,
                        push_sender=push_sender,
                        email_sender=email_sender,
                        now=current,
                    )
                except Exception as exc:
                    logger.warning(
                        "event broadcast delivery failed",
                        extra={"delivery_id": str(delivery.id)},
                    )
                    await self._mark_failed(delivery.id, str(exc))
                    failed += 1
                    continue
                if delivered:
                    sent += 1
                else:
                    await self._mark_failed(delivery.id, "No delivery target accepted the update")
                    failed += 1

            if len(claimed_rows) < batch_size:
                break

        return BroadcastDeliverySummary(sent=sent, failed=failed, cancelled=cancelled)

    async def _deliver(
        self,
        delivery: BroadcastDelivery,
        *,
        push_sender: WebPushSender,
        email_sender: EmailSender,
        now: datetime,
    ) -> bool:
        if delivery.channel == DeliveryChannel.EMAIL:
            if delivery.email is None:
                return False
            await email_sender.send(delivery.email)
            return True

        if delivery.push_payload is None:
            return False

        delivered = False
        gone_target_ids: list[UUID] = []
        for target in delivery.push_targets:
            try:
                result = await push_sender.send(
                    endpoint=target.endpoint,
                    p256dh=target.p256dh,
                    auth=target.auth,
                    payload=delivery.push_payload,
                )
            except Exception:
                logger.warning(
                    "event broadcast push delivery failed",
                    extra={"delivery_id": str(delivery.id)},
                )
                continue
            if result.gone:
                gone_target_ids.append(target.id)
            delivered = delivered or result.delivered

        if gone_target_ids:
            try:
                async with self._transaction():
                    for subscription_id in gone_target_ids:
                        await self._users.revoke_push_target(
                            user_id=delivery.user_id,
                            subscription_id=subscription_id,
                            now=now,
                        )
            except Exception:
                logger.warning(
                    "could not revoke a gone broadcast push target",
                    extra={"delivery_id": str(delivery.id)},
                )
        return delivered

    async def _mark_failed(self, delivery_id: UUID, error: str) -> None:
        async with self._transaction():
            await self._repository.fail_claimed_delivery(delivery_id, error)
