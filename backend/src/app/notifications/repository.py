"""Queries for the notification domain."""

from collections.abc import Sequence
from datetime import datetime
from typing import Any, cast
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.engine import CursorResult
from sqlalchemy.ext.asyncio import AsyncSession

from app.notifications.enums import (
    DeliveryChannel,
    NotificationStatus,
    NotificationType,
)
from app.notifications.models import ScheduledNotification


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
