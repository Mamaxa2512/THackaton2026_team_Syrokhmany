"""Data access for event updates, preferences and broadcast deliveries."""

from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.notifications.enums import BroadcastDeliveryStatus
from app.notifications.models import (
    EventBroadcastDelivery,
    EventUpdate,
    EventUpdatePreference,
)


class EventUpdateRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list_updates(
        self,
        event_id: UUID,
        *,
        limit: int,
        offset: int,
    ) -> tuple[Sequence[EventUpdate], int]:
        total = await self._session.scalar(
            select(func.count()).select_from(EventUpdate).where(EventUpdate.event_id == event_id)
        )
        items = (
            await self._session.scalars(
                select(EventUpdate)
                .where(EventUpdate.event_id == event_id)
                .order_by(EventUpdate.created_at.desc(), EventUpdate.id.desc())
                .limit(limit)
                .offset(offset)
            )
        ).all()
        return items, total or 0

    async def add_update(self, record: EventUpdate) -> None:
        self._session.add(record)
        await self._session.flush()

    async def add_deliveries(self, records: Sequence[EventBroadcastDelivery]) -> None:
        if records:
            self._session.add_all(records)
            await self._session.flush()

    async def get_preferences(
        self,
        event_id: UUID,
        user_id: UUID,
    ) -> EventUpdatePreference | None:
        return await self._session.scalar(
            select(EventUpdatePreference).where(
                EventUpdatePreference.event_id == event_id,
                EventUpdatePreference.user_id == user_id,
            )
        )

    async def get_preferences_for_users(
        self,
        event_id: UUID,
        user_ids: Sequence[UUID],
    ) -> dict[UUID, EventUpdatePreference]:
        if not user_ids:
            return {}
        records = (
            await self._session.scalars(
                select(EventUpdatePreference).where(
                    EventUpdatePreference.event_id == event_id,
                    EventUpdatePreference.user_id.in_(user_ids),
                )
            )
        ).all()
        return {record.user_id: record for record in records}

    async def ensure_preferences(
        self,
        event_id: UUID,
        user_id: UUID,
    ) -> EventUpdatePreference:
        statement = (
            pg_insert(EventUpdatePreference)
            .values(event_id=event_id, user_id=user_id)
            .on_conflict_do_nothing(
                constraint="uq_event_update_preferences_event_user",
            )
        )
        await self._session.execute(statement)
        record = await self._session.scalar(
            select(EventUpdatePreference)
            .where(
                EventUpdatePreference.event_id == event_id,
                EventUpdatePreference.user_id == user_id,
            )
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        assert record is not None
        return record

    async def get_update(self, update_id: UUID) -> EventUpdate | None:
        return await self._session.get(EventUpdate, update_id)

    async def lock_queued_deliveries(
        self,
        *,
        limit: int,
    ) -> Sequence[EventBroadcastDelivery]:
        statement = (
            select(EventBroadcastDelivery)
            .where(EventBroadcastDelivery.status == BroadcastDeliveryStatus.QUEUED)
            .order_by(
                EventBroadcastDelivery.created_at.asc(),
                EventBroadcastDelivery.id.asc(),
            )
            .limit(limit)
            .with_for_update(skip_locked=True)
            .execution_options(populate_existing=True)
        )
        return (await self._session.scalars(statement)).all()

    async def fail_claimed_delivery(self, delivery_id: UUID, error: str) -> None:
        await self._session.execute(
            update(EventBroadcastDelivery)
            .where(
                EventBroadcastDelivery.id == delivery_id,
                EventBroadcastDelivery.status == BroadcastDeliveryStatus.SENT,
            )
            .values(
                status=BroadcastDeliveryStatus.FAILED,
                error=error[:1000],
            )
        )
