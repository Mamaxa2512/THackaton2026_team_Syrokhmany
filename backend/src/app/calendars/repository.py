"""Queries for the calendar aggregates only."""

from collections.abc import Sequence
from datetime import datetime
from typing import Any, cast
from uuid import UUID

from sqlalchemy import delete, exists, func, or_, select, update
from sqlalchemy.engine import CursorResult
from sqlalchemy.ext.asyncio import AsyncSession

from app.calendars.enums import (
    CalendarConnectionStatus,
    CalendarLinkState,
    CalendarProviderName,
    CalendarSyncJobStatus,
)
from app.calendars.models import (
    CalendarConnection,
    CalendarEventLink,
    CalendarOAuthState,
    CalendarSyncJob,
)


class CalendarRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    # -- OAuth state -----------------------------------------------------

    async def create_oauth_state(
        self,
        *,
        user_id: UUID,
        provider: CalendarProviderName,
        state_hash: str,
        code_verifier_enc: str,
        expires_at: datetime,
    ) -> CalendarOAuthState:
        state = CalendarOAuthState(
            user_id=user_id,
            provider=provider,
            state_hash=state_hash,
            code_verifier_enc=code_verifier_enc,
            expires_at=expires_at,
        )
        self._session.add(state)
        await self._session.flush()
        return state

    async def get_oauth_state_for_update(
        self,
        state_hash: str,
    ) -> CalendarOAuthState | None:
        return await self._session.scalar(
            select(CalendarOAuthState)
            .where(CalendarOAuthState.state_hash == state_hash)
            .with_for_update()
        )

    async def delete_expired_oauth_states(self, now: datetime) -> None:
        await self._session.execute(
            delete(CalendarOAuthState).where(CalendarOAuthState.expires_at <= now)
        )

    # -- Connections -----------------------------------------------------

    async def get_connection(self, connection_id: UUID) -> CalendarConnection | None:
        return await self._session.get(CalendarConnection, connection_id)

    async def get_connection_for_update(
        self,
        connection_id: UUID,
    ) -> CalendarConnection | None:
        return await self._session.scalar(
            select(CalendarConnection)
            .where(CalendarConnection.id == connection_id)
            .with_for_update()
        )

    async def get_owned_connection(
        self,
        *,
        connection_id: UUID,
        user_id: UUID,
    ) -> CalendarConnection | None:
        return await self._session.scalar(
            select(CalendarConnection).where(
                CalendarConnection.id == connection_id,
                CalendarConnection.user_id == user_id,
            )
        )

    async def get_owned_connection_for_update(
        self,
        *,
        connection_id: UUID,
        user_id: UUID,
    ) -> CalendarConnection | None:
        return await self._session.scalar(
            select(CalendarConnection)
            .where(
                CalendarConnection.id == connection_id,
                CalendarConnection.user_id == user_id,
            )
            .with_for_update()
        )

    async def get_by_account(
        self,
        *,
        user_id: UUID,
        provider: CalendarProviderName,
        provider_account_id: str,
    ) -> CalendarConnection | None:
        return await self._session.scalar(
            select(CalendarConnection).where(
                CalendarConnection.user_id == user_id,
                CalendarConnection.provider == provider,
                CalendarConnection.provider_account_id == provider_account_id,
            )
        )

    async def list_connections(
        self,
        user_id: UUID,
    ) -> Sequence[CalendarConnection]:
        return (
            await self._session.scalars(
                select(CalendarConnection)
                .where(CalendarConnection.user_id == user_id)
                .order_by(
                    CalendarConnection.created_at.asc(),
                    CalendarConnection.id.asc(),
                )
            )
        ).all()

    async def create_connection(self, **values: Any) -> CalendarConnection:
        connection = CalendarConnection(**values)
        self._session.add(connection)
        await self._session.flush()
        return connection

    async def delete_pending_jobs(self, connection_id: UUID) -> None:
        await self._session.execute(
            delete(CalendarSyncJob).where(
                CalendarSyncJob.connection_id == connection_id,
                CalendarSyncJob.status == CalendarSyncJobStatus.PENDING,
            )
        )

    # -- Event links -----------------------------------------------------

    async def list_links(self, connection_id: UUID) -> Sequence[CalendarEventLink]:
        return (
            await self._session.scalars(
                select(CalendarEventLink).where(CalendarEventLink.connection_id == connection_id)
            )
        ).all()

    async def get_link(
        self,
        *,
        connection_id: UUID,
        agenda_item_id: UUID,
    ) -> CalendarEventLink | None:
        return await self._session.scalar(
            select(CalendarEventLink).where(
                CalendarEventLink.connection_id == connection_id,
                CalendarEventLink.agenda_item_id == agenda_item_id,
            )
        )

    async def create_link(self, **values: Any) -> CalendarEventLink:
        link = CalendarEventLink(**values)
        self._session.add(link)
        await self._session.flush()
        return link

    async def delete_link(self, link: CalendarEventLink) -> None:
        await self._session.delete(link)

    async def delete_links(self, connection_id: UUID) -> None:
        await self._session.execute(
            delete(CalendarEventLink).where(CalendarEventLink.connection_id == connection_id)
        )

    async def count_missing_links(
        self,
        connection_ids: Sequence[UUID],
    ) -> dict[UUID, int]:
        """Count links the user deleted externally, for the status view."""
        if not connection_ids:
            return {}
        rows = await self._session.execute(
            select(
                CalendarEventLink.connection_id,
                func.count(CalendarEventLink.id),
            )
            .where(
                CalendarEventLink.connection_id.in_(connection_ids),
                CalendarEventLink.sync_state == CalendarLinkState.MISSING_EXTERNALLY,
            )
            .group_by(CalendarEventLink.connection_id)
        )
        return {connection_id: count for connection_id, count in rows.all()}

    # -- Sync jobs -------------------------------------------------------

    async def create_job(
        self,
        *,
        connection_id: UUID,
        run_after: datetime,
    ) -> CalendarSyncJob:
        job = CalendarSyncJob(
            connection_id=connection_id,
            run_after=run_after,
            status=CalendarSyncJobStatus.PENDING,
        )
        self._session.add(job)
        await self._session.flush()
        return job

    async def find_active_job(self, connection_id: UUID) -> CalendarSyncJob | None:
        return await self._session.scalar(
            select(CalendarSyncJob)
            .where(
                CalendarSyncJob.connection_id == connection_id,
                CalendarSyncJob.status.in_(
                    [
                        CalendarSyncJobStatus.PENDING,
                        CalendarSyncJobStatus.RUNNING,
                    ]
                ),
            )
            .order_by(CalendarSyncJob.created_at.asc())
            .limit(1)
        )

    async def requeue_stale_running_jobs(
        self,
        *,
        now: datetime,
        stale_before: datetime,
    ) -> int:
        """Recover jobs whose worker died while they were claimed."""
        result = await self._session.execute(
            update(CalendarSyncJob)
            .where(
                CalendarSyncJob.status == CalendarSyncJobStatus.RUNNING,
                CalendarSyncJob.run_after < stale_before,
            )
            .values(
                status=CalendarSyncJobStatus.PENDING,
                run_after=now,
            )
        )
        cursor = cast(CursorResult[Any], result)
        return int(cursor.rowcount or 0)

    async def claim_next_job(self, now: datetime) -> CalendarSyncJob | None:
        """Claim one due job for this worker; other workers skip it."""
        job = await self._session.scalar(
            select(CalendarSyncJob)
            .where(
                CalendarSyncJob.status == CalendarSyncJobStatus.PENDING,
                CalendarSyncJob.run_after <= now,
            )
            .order_by(
                CalendarSyncJob.run_after.asc(),
                CalendarSyncJob.created_at.asc(),
                CalendarSyncJob.id.asc(),
            )
            .with_for_update(skip_locked=True)
            .limit(1)
        )
        if job is None:
            return None
        job.status = CalendarSyncJobStatus.RUNNING
        job.attempts += 1
        # Refresh the timestamp so a crashed worker's job can be detected.
        job.run_after = now
        await self._session.flush()
        return job

    async def list_connections_due(
        self,
        cutoff: datetime,
    ) -> Sequence[CalendarConnection]:
        """Active connections that are due and have no queued job."""
        active_job = exists().where(
            CalendarSyncJob.connection_id == CalendarConnection.id,
            CalendarSyncJob.status.in_(
                [
                    CalendarSyncJobStatus.PENDING,
                    CalendarSyncJobStatus.RUNNING,
                ]
            ),
        )
        return (
            await self._session.scalars(
                select(CalendarConnection)
                .where(
                    CalendarConnection.status == CalendarConnectionStatus.ACTIVE,
                    CalendarConnection.sync_enabled.is_(True),
                    or_(
                        CalendarConnection.last_synced_at.is_(None),
                        CalendarConnection.last_synced_at < cutoff,
                    ),
                    ~active_job,
                )
                .order_by(
                    CalendarConnection.last_synced_at.asc().nulls_first(),
                    CalendarConnection.created_at.asc(),
                )
            )
        ).all()
