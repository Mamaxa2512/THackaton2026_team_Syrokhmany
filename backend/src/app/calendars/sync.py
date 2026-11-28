"""Reconcile-based one-way sync of the personal plan to external calendars."""

import logging
import random
from datetime import datetime, timedelta
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.agenda.schemas import AgendaItemRead
from app.calendars.enums import (
    CalendarConnectionStatus,
    CalendarLinkState,
    CalendarSyncJobStatus,
)
from app.calendars.exceptions import CalendarConnectionNotFound
from app.calendars.models import CalendarConnection, CalendarSyncJob
from app.calendars.providers import (
    CalendarEventPayload,
    CalendarProvider,
    CalendarProviderError,
    CalendarProviders,
    ExternalEvent,
    ProviderErrorKind,
)
from app.calendars.repository import CalendarRepository
from app.core.clock import Clock
from app.core.config import Settings
from app.core.token_cipher import TokenCipher, get_token_cipher
from app.participation.service import ParticipationService

logger = logging.getLogger(__name__)

MAX_ATTEMPTS = 5
STALE_JOB_AFTER = timedelta(minutes=30)
REFRESH_SKEW = timedelta(seconds=60)
MIN_BACKOFF_SECONDS = 60
MAX_BACKOFF_SECONDS = 60 * 60
MAX_JITTER_SECONDS = 30


def _payload(item: AgendaItemRead, *, app_url: str) -> CalendarEventPayload:
    description_parts = [
        part
        for part in (
            item.description,
            item.track.name if item.track is not None else None,
        )
        if part
    ]
    return CalendarEventPayload(
        ical_uid=f"agenda-item-{item.id}@event-experience",
        summary=item.title,
        description="\n".join(description_parts),
        location=item.room.name if item.room is not None else "",
        url=item.online_url or f"{app_url.rstrip('/')}/my-plan",
        start_at=item.time_slot.start_at,
        end_at=item.time_slot.end_at,
        timezone="UTC",
    )


def _backoff_delay(attempts: int, retry_after: int | None) -> timedelta:
    if retry_after is not None:
        return timedelta(seconds=retry_after)
    seconds = min(MIN_BACKOFF_SECONDS * (2 ** max(attempts - 1, 0)), MAX_BACKOFF_SECONDS)
    return timedelta(seconds=seconds + random.uniform(0, MAX_JITTER_SECONDS))


class CalendarSyncService:
    def __init__(self, session: AsyncSession) -> None:
        self._repository = CalendarRepository(session)
        self._participation = ParticipationService(session)

    async def enqueue_due(
        self,
        *,
        now: datetime,
        interval_minutes: int,
    ) -> int:
        cutoff = now - timedelta(minutes=interval_minutes)
        await self._repository.requeue_stale_running_jobs(
            now=now,
            stale_before=now - STALE_JOB_AFTER,
        )
        connections = await self._repository.list_connections_due(cutoff)
        queued = 0
        for connection in connections:
            if await self._repository.find_active_job(connection.id) is not None:
                continue
            await self._repository.create_job(connection_id=connection.id, run_after=now)
            queued += 1
        return queued

    async def process_next(
        self,
        *,
        providers: CalendarProviders,
        clock: Clock,
        settings: Settings,
    ) -> bool:
        """Claim and run one job. The caller owns the transaction."""
        now = clock.now()
        job = await self._repository.claim_next_job(now)
        if job is None:
            return False
        await self._run_job(job, providers=providers, clock=clock, settings=settings)
        return True

    async def reconcile_connection(
        self,
        *,
        connection_id: UUID,
        providers: CalendarProviders,
        clock: Clock,
        settings: Settings,
    ) -> None:
        """Run a reconcile for one connection without requiring a job row."""
        connection = await self._repository.get_connection_for_update(connection_id)
        if connection is None:
            raise CalendarConnectionNotFound("Calendar connection not found")
        if connection.status != CalendarConnectionStatus.ACTIVE or not connection.sync_enabled:
            return
        await self._reconcile_with_retry(
            connection,
            providers=providers,
            clock=clock,
            settings=settings,
        )
        connection.last_synced_at = clock.now()

    async def _run_job(
        self,
        job: CalendarSyncJob,
        *,
        providers: CalendarProviders,
        clock: Clock,
        settings: Settings,
    ) -> None:
        now = clock.now()
        connection = await self._repository.get_connection_for_update(job.connection_id)
        if connection is None:
            job.status = CalendarSyncJobStatus.DONE
            return
        if connection.status != CalendarConnectionStatus.ACTIVE or not connection.sync_enabled:
            job.status = CalendarSyncJobStatus.DONE
            return

        try:
            await self._reconcile_with_retry(
                connection,
                providers=providers,
                clock=clock,
                settings=settings,
            )
        except CalendarProviderError as exc:
            job.last_error = exc.kind.value[:1000]
            if exc.requires_reauth:
                job.status = CalendarSyncJobStatus.FAILED
            elif exc.retryable and job.attempts < MAX_ATTEMPTS:
                job.status = CalendarSyncJobStatus.PENDING
                job.run_after = now + _backoff_delay(job.attempts, exc.retry_after_seconds)
            else:
                job.status = CalendarSyncJobStatus.FAILED
                if connection.status == CalendarConnectionStatus.ACTIVE:
                    connection.status = CalendarConnectionStatus.ERROR
        except Exception as exc:  # noqa: BLE001 - one bad job must not stop the worker
            job.last_error = type(exc).__name__[:1000]
            if job.attempts < MAX_ATTEMPTS:
                job.status = CalendarSyncJobStatus.PENDING
                job.run_after = now + _backoff_delay(job.attempts, None)
            else:
                job.status = CalendarSyncJobStatus.FAILED
                if connection.status == CalendarConnectionStatus.ACTIVE:
                    connection.status = CalendarConnectionStatus.ERROR
            logger.exception(
                "calendar sync job failed",
                extra={"job_id": str(job.id), "connection_id": str(job.connection_id)},
            )
        else:
            job.status = CalendarSyncJobStatus.DONE
            connection.last_synced_at = now

    async def _reconcile_with_retry(
        self,
        connection: CalendarConnection,
        *,
        providers: CalendarProviders,
        clock: Clock,
        settings: Settings,
    ) -> None:
        provider = providers.get(connection.provider)
        cipher = get_token_cipher(settings)
        now = clock.now()
        try:
            await self._reconcile_once(
                connection,
                provider=provider,
                cipher=cipher,
                now=now,
                app_url=settings.app_url,
            )
        except CalendarProviderError as exc:
            if exc.kind is not ProviderErrorKind.UNAUTHORIZED:
                self._apply_connection_error(connection, exc)
                raise
            # The access token may have been revoked early; refresh and retry once.
            await self._refresh(connection, provider=provider, cipher=cipher, now=now)
            try:
                await self._reconcile_once(
                    connection,
                    provider=provider,
                    cipher=cipher,
                    now=now,
                    app_url=settings.app_url,
                )
            except CalendarProviderError as retry_exc:
                self._apply_connection_error(connection, retry_exc)
                raise retry_exc

    @staticmethod
    def _apply_connection_error(
        connection: CalendarConnection,
        exc: CalendarProviderError,
    ) -> None:
        if exc.requires_reauth:
            connection.status = CalendarConnectionStatus.REAUTH_REQUIRED

    async def _reconcile_once(
        self,
        connection: CalendarConnection,
        *,
        provider: CalendarProvider,
        cipher: TokenCipher,
        now: datetime,
        app_url: str,
    ) -> None:
        access_token = await self._access_token(
            connection,
            provider=provider,
            cipher=cipher,
            now=now,
        )

        calendar_id = connection.external_calendar_id
        if not calendar_id:
            calendar_id = await provider.ensure_calendar(
                access_token=access_token,
                external_calendar_id=None,
            )
            connection.external_calendar_id = calendar_id

        items = await self._participation.list_plan_items(connection.user_id)
        links = {
            link.agenda_item_id: link for link in await self._repository.list_links(connection.id)
        }
        selected: set[UUID] = set()

        for item in items:
            selected.add(item.id)
            payload = _payload(item, app_url=app_url)
            link = links.get(item.id)

            if link is not None and link.sync_state == CalendarLinkState.MISSING_EXTERNALLY:
                # The user deleted it externally; never recreate it automatically.
                continue

            if link is None:
                event = await provider.create_event(
                    access_token=access_token,
                    calendar_id=calendar_id,
                    payload=payload,
                )
                await self._repository.create_link(
                    connection_id=connection.id,
                    agenda_item_id=item.id,
                    external_event_id=event.id,
                    ical_uid=payload.ical_uid,
                    etag_or_change_key=event.etag,
                    sync_state=CalendarLinkState.SYNCED,
                    last_synced_at=now,
                )
                continue

            try:
                event = await self._update_or_recover(
                    provider,
                    access_token=access_token,
                    calendar_id=calendar_id,
                    link_event_id=link.external_event_id,
                    payload=payload,
                )
            except CalendarProviderError as exc:
                if exc.kind is ProviderErrorKind.NOT_FOUND:
                    link.sync_state = CalendarLinkState.MISSING_EXTERNALLY
                    link.last_synced_at = now
                    continue
                link.sync_state = CalendarLinkState.ERROR
                raise

            link.external_event_id = event.id
            link.etag_or_change_key = event.etag
            link.sync_state = CalendarLinkState.SYNCED
            link.last_synced_at = now

        for item_id, link in links.items():
            if item_id in selected:
                continue
            try:
                if (
                    link.external_event_id
                    and link.sync_state != CalendarLinkState.MISSING_EXTERNALLY
                ):
                    await provider.delete_event(
                        access_token=access_token,
                        calendar_id=calendar_id,
                        external_event_id=link.external_event_id,
                    )
            except CalendarProviderError as exc:
                if exc.kind is not ProviderErrorKind.NOT_FOUND:
                    raise
            await self._repository.delete_link(link)

    async def _update_or_recover(
        self,
        provider: CalendarProvider,
        *,
        access_token: str,
        calendar_id: str,
        link_event_id: str | None,
        payload: CalendarEventPayload,
    ) -> ExternalEvent:
        if link_event_id:
            return await provider.update_event(
                access_token=access_token,
                calendar_id=calendar_id,
                external_event_id=link_event_id,
                payload=payload,
            )

        existing = await provider.find_event(
            access_token=access_token,
            calendar_id=calendar_id,
            ical_uid=payload.ical_uid,
        )
        if existing is None:
            return await provider.create_event(
                access_token=access_token,
                calendar_id=calendar_id,
                payload=payload,
            )
        return await provider.update_event(
            access_token=access_token,
            calendar_id=calendar_id,
            external_event_id=existing.id,
            payload=payload,
        )

    async def _access_token(
        self,
        connection: CalendarConnection,
        *,
        provider: CalendarProvider,
        cipher: TokenCipher,
        now: datetime,
    ) -> str:
        if connection.access_token_enc is not None:
            if connection.expires_at is None or connection.expires_at > now + REFRESH_SKEW:
                return cipher.decrypt(connection.access_token_enc)
        return await self._refresh(
            connection,
            provider=provider,
            cipher=cipher,
            now=now,
        )

    async def _refresh(
        self,
        connection: CalendarConnection,
        *,
        provider: CalendarProvider,
        cipher: TokenCipher,
        now: datetime,
    ) -> str:
        if not connection.refresh_token_enc:
            connection.status = CalendarConnectionStatus.REAUTH_REQUIRED
            raise CalendarProviderError(ProviderErrorKind.INVALID_GRANT)

        refresh_token = cipher.decrypt(connection.refresh_token_enc)
        try:
            credentials = await provider.refresh(refresh_token=refresh_token)
        except CalendarProviderError as exc:
            if exc.requires_reauth:
                connection.status = CalendarConnectionStatus.REAUTH_REQUIRED
            raise

        connection.access_token_enc = cipher.encrypt(credentials.access_token)
        if credentials.refresh_token:
            connection.refresh_token_enc = cipher.encrypt(credentials.refresh_token)
        connection.expires_at = (
            now + timedelta(seconds=credentials.expires_in)
            if credentials.expires_in is not None
            else None
        )
        connection.scopes = list(credentials.scopes)
        return credentials.access_token
