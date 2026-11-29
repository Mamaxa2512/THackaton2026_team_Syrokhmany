"""Queries for the notification domain."""

from collections.abc import Sequence
from datetime import datetime
from typing import Any, cast
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.engine import CursorResult
from sqlalchemy.ext.asyncio import AsyncSession

from app.notifications.enums import (
    DeliveryChannel,
    NotificationStatus,
    NotificationType,
)
from app.notifications.models import EventAnnouncement, ScheduledNotification


class NotificationRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def insert_digest_if_absent(
        self,
        *,
        user_id: UUID,
        event_id: UUID,
        dedupe_key: str,
        params: dict[str, Any],
        send_at: datetime,
    ) -> int:
        """Insert a PLAN_DIGEST row; return 1 when it was created, 0 otherwise."""
        statement = (
            pg_insert(ScheduledNotification)
            .values(
                user_id=user_id,
                event_id=event_id,
                type=NotificationType.PLAN_DIGEST,
                dedupe_key=dedupe_key,
                params=params,
                send_at=send_at,
                status=NotificationStatus.SCHEDULED,
                channel=DeliveryChannel.EMAIL,
            )
            .on_conflict_do_nothing(
                index_elements=[ScheduledNotification.dedupe_key],
            )
        )
        result = await self._session.execute(statement)
        cursor = cast(CursorResult[Any], result)
        return int(cursor.rowcount or 0)

    async def list_due_digests(
        self,
        *,
        now: datetime,
    ) -> Sequence[ScheduledNotification]:
        statement = (
            select(ScheduledNotification)
            .where(
                ScheduledNotification.type == NotificationType.PLAN_DIGEST,
                ScheduledNotification.status == NotificationStatus.SCHEDULED,
                ScheduledNotification.send_at <= now,
            )
            .order_by(
                ScheduledNotification.send_at.asc(),
                ScheduledNotification.id.asc(),
            )
        )
        return (await self._session.scalars(statement)).all()

    async def upsert_notification(
        self,
        *,
        user_id: UUID,
        event_id: UUID | None,
        agenda_item_id: UUID | None,
        type_: NotificationType,
        dedupe_key: str,
        params: dict[str, Any],
        send_at: datetime,
        channel: DeliveryChannel,
        reset_sent: bool,
    ) -> None:
        """Insert the row, or refresh it unless it was already sent."""
        statement = pg_insert(ScheduledNotification).values(
            user_id=user_id,
            event_id=event_id,
            agenda_item_id=agenda_item_id,
            type=type_,
            dedupe_key=dedupe_key,
            params=params,
            send_at=send_at,
            status=NotificationStatus.SCHEDULED,
            channel=channel,
        )
        update_values: dict[str, Any] = {
            "status": NotificationStatus.SCHEDULED,
            "send_at": statement.excluded.send_at,
            "params": statement.excluded.params,
            "channel": statement.excluded.channel,
            "event_id": statement.excluded.event_id,
            "agenda_item_id": statement.excluded.agenda_item_id,
            "error": None,
            "sent_at": None,
        }
        if reset_sent:
            statement = statement.on_conflict_do_update(
                index_elements=[ScheduledNotification.dedupe_key],
                set_=update_values,
            )
        else:
            statement = statement.on_conflict_do_update(
                index_elements=[ScheduledNotification.dedupe_key],
                set_=update_values,
                where=(ScheduledNotification.status != NotificationStatus.SENT),
            )
        await self._session.execute(statement)

    async def list_tracked_reminders(self) -> Sequence[ScheduledNotification]:
        """Return live slot reminders, newest state from the database."""
        statement = (
            select(ScheduledNotification)
            .where(
                ScheduledNotification.type == NotificationType.SLOT_REMINDER,
                ScheduledNotification.status != NotificationStatus.CANCELLED,
            )
            .order_by(
                ScheduledNotification.user_id.asc(),
                ScheduledNotification.agenda_item_id.asc(),
                ScheduledNotification.id.asc(),
            )
            .execution_options(populate_existing=True)
        )
        return (await self._session.scalars(statement)).all()

    async def lock_due(
        self,
        *,
        now: datetime,
        limit: int,
        types: Sequence[NotificationType],
    ) -> Sequence[ScheduledNotification]:
        """Claim due rows; skipped rows stay available to another worker."""
        statement = (
            select(ScheduledNotification)
            .where(
                ScheduledNotification.status == NotificationStatus.SCHEDULED,
                ScheduledNotification.send_at <= now,
                ScheduledNotification.type.in_(types),
            )
            .order_by(
                ScheduledNotification.send_at.asc(),
                ScheduledNotification.id.asc(),
            )
            .limit(limit)
            .with_for_update(skip_locked=True)
            .execution_options(populate_existing=True)
        )
        return (await self._session.scalars(statement)).all()

    async def mark_failed(self, notification_id: UUID, *, error: str) -> None:
        """Mark a claimed row failed; it is never retried."""
        await self._session.execute(
            update(ScheduledNotification)
            .where(
                ScheduledNotification.id == notification_id,
                ScheduledNotification.status == NotificationStatus.SENT,
            )
            .values(
                status=NotificationStatus.FAILED,
                error=error,
            )
        )

    async def set_channel(self, notification_id: UUID, channel: DeliveryChannel) -> None:
        await self._session.execute(
            update(ScheduledNotification)
            .where(
                ScheduledNotification.id == notification_id,
                ScheduledNotification.status == NotificationStatus.SENT,
            )
            .values(channel=channel)
        )

    async def add_announcement(self, announcement: EventAnnouncement) -> EventAnnouncement:
        self._session.add(announcement)
        await self._session.flush()
        return announcement

    async def list_announcements(
        self,
        event_id: UUID,
        *,
        limit: int,
        offset: int,
    ) -> Sequence[EventAnnouncement]:
        statement = (
            select(EventAnnouncement)
            .where(EventAnnouncement.event_id == event_id)
            .order_by(
                EventAnnouncement.sent_at.desc(),
                EventAnnouncement.id.desc(),
            )
            .limit(limit)
            .offset(offset)
        )
        return (await self._session.scalars(statement)).all()

    async def count_announcements(self, event_id: UUID) -> int:
        total = await self._session.scalar(
            select(func.count())
            .select_from(EventAnnouncement)
            .where(EventAnnouncement.event_id == event_id)
        )
        return total or 0
