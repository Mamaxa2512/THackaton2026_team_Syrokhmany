from datetime import timedelta

import pytest
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agenda.models import AgendaItem, TimeSlot
from app.calendars.enums import (
    CalendarConnectionStatus,
    CalendarLinkState,
    CalendarProviderName,
    CalendarSyncJobStatus,
)
from app.calendars.models import CalendarConnection, CalendarEventLink, CalendarSyncJob
from app.calendars.providers import CalendarProviderError, CalendarProviders, ProviderErrorKind
from app.calendars.service import CalendarService
from app.calendars.sync import CalendarSyncService
from app.core.config import Settings
from app.core.token_cipher import get_token_cipher
from app.participation.models import AgendaSelection
from app.users.models import User
from tests.calendars.fakes import FakeCalendarProvider
from tests.calendars.helpers import connect_directly
from tests.factories import (
    create_agenda_item,
    create_agenda_selection,
    create_event,
    create_user,
)
from tests.support import FrozenClock


async def _seed_plan(
    db_session: AsyncSession,
) -> tuple[User, AgendaItem, AgendaItem]:
    user = await create_user(db_session)
    event = await create_event(db_session)
    first = await create_agenda_item(db_session, event, title="Opening keynote")
    second = await create_agenda_item(
        db_session,
        event,
        title="Hackathon kickoff",
        order=1,
    )
    await create_agenda_selection(db_session, user, first)
    await create_agenda_selection(db_session, user, second)
    return user, first, second


async def _reconcile(
    db_session: AsyncSession,
    connection: CalendarConnection,
    *,
    providers: CalendarProviders,
    clock: FrozenClock,
    settings: Settings,
) -> None:
    await CalendarSyncService(db_session).reconcile_connection(
        connection_id=connection.id,
        providers=providers,
        clock=clock,
        settings=settings,
    )


async def test_create_is_idempotent_and_never_duplicates(
    db_session: AsyncSession,
    google: FakeCalendarProvider,
    calendar_providers: CalendarProviders,
    clock: FrozenClock,
    settings: Settings,
) -> None:
    user, _, _ = await _seed_plan(db_session)
    connection = await connect_directly(
        db_session,
        user,
        provider=CalendarProviderName.GOOGLE,
        providers=calendar_providers,
        clock=clock,
        settings=settings,
    )

    await _reconcile(
        db_session,
        connection,
        providers=calendar_providers,
        clock=clock,
        settings=settings,
    )

    assert len(google.events) == 2
    assert len(google.create_calls) == 2
    links = (await db_session.scalars(select(CalendarEventLink))).all()
    assert len(links) == 2
    assert all(link.sync_state == CalendarLinkState.SYNCED for link in links)
    assert all(link.ical_uid.startswith("agenda-item-") for link in links)

    await _reconcile(
        db_session,
        connection,
        providers=calendar_providers,
        clock=clock,
        settings=settings,
    )

    assert len(google.events) == 2
    assert len(google.create_calls) == 2
    assert len(google.update_calls) == 2


async def test_changing_a_selected_item_updates_the_same_event(
    db_session: AsyncSession,
    google: FakeCalendarProvider,
    calendar_providers: CalendarProviders,
    clock: FrozenClock,
    settings: Settings,
) -> None:
    user, first, _ = await _seed_plan(db_session)
    connection = await connect_directly(
        db_session,
        user,
        provider=CalendarProviderName.GOOGLE,
        providers=calendar_providers,
        clock=clock,
        settings=settings,
    )
    await _reconcile(
        db_session,
        connection,
        providers=calendar_providers,
        clock=clock,
        settings=settings,
    )
    link = await db_session.scalar(
        select(CalendarEventLink).where(CalendarEventLink.agenda_item_id == first.id)
    )
    assert link is not None
    external_id = link.external_event_id

    first.title = "Opening keynote (moved)"
    time_slot = await db_session.scalar(select(TimeSlot).where(TimeSlot.agenda_item_id == first.id))
    assert time_slot is not None
    time_slot.start_at = time_slot.start_at + timedelta(hours=1)
    time_slot.end_at = time_slot.end_at + timedelta(hours=1)
    await db_session.flush()

    await _reconcile(
        db_session,
        connection,
        providers=calendar_providers,
        clock=clock,
        settings=settings,
    )

    assert len(google.events) == 2
    assert external_id in google.events
    updated = google.events[external_id].payload
    assert updated.summary == "Opening keynote (moved)"
    assert updated.start_at == time_slot.start_at
    assert google.update_calls[-1][0] == external_id


async def test_removing_a_selection_deletes_the_external_event(
    db_session: AsyncSession,
    google: FakeCalendarProvider,
    calendar_providers: CalendarProviders,
    clock: FrozenClock,
    settings: Settings,
) -> None:
    user, first, _ = await _seed_plan(db_session)
    connection = await connect_directly(
        db_session,
        user,
        provider=CalendarProviderName.GOOGLE,
        providers=calendar_providers,
        clock=clock,
        settings=settings,
    )
    await _reconcile(
        db_session,
        connection,
        providers=calendar_providers,
        clock=clock,
        settings=settings,
    )
    link = await db_session.scalar(
        select(CalendarEventLink).where(CalendarEventLink.agenda_item_id == first.id)
    )
    assert link is not None
    external_id = link.external_event_id

    await db_session.execute(
        delete(AgendaSelection).where(AgendaSelection.agenda_item_id == first.id)
    )
    await db_session.flush()
    await _reconcile(
        db_session,
        connection,
        providers=calendar_providers,
        clock=clock,
        settings=settings,
    )

    assert external_id not in google.events
    assert external_id in google.delete_calls
    remaining = (await db_session.scalars(select(CalendarEventLink))).all()
    assert len(remaining) == 1
    assert remaining[0].agenda_item_id != first.id


async def test_external_deletion_marks_the_link_and_is_never_recreated(
    db_session: AsyncSession,
    google: FakeCalendarProvider,
    calendar_providers: CalendarProviders,
    clock: FrozenClock,
    settings: Settings,
) -> None:
    user, first, _ = await _seed_plan(db_session)
    connection = await connect_directly(
        db_session,
        user,
        provider=CalendarProviderName.GOOGLE,
        providers=calendar_providers,
        clock=clock,
        settings=settings,
    )
    await _reconcile(
        db_session,
        connection,
        providers=calendar_providers,
        clock=clock,
        settings=settings,
    )
    link = await db_session.scalar(
        select(CalendarEventLink).where(CalendarEventLink.agenda_item_id == first.id)
    )
    assert link is not None
    creates_before = len(google.create_calls)
    google.remove_externally(link.ical_uid)

    await _reconcile(
        db_session,
        connection,
        providers=calendar_providers,
        clock=clock,
        settings=settings,
    )

    assert link.sync_state == CalendarLinkState.MISSING_EXTERNALLY
    assert len(google.create_calls) == creates_before

    listed = await CalendarService(db_session).list_connections(user.id)
    assert listed[0].missing_event_count == 1

    await _reconcile(
        db_session,
        connection,
        providers=calendar_providers,
        clock=clock,
        settings=settings,
    )

    assert link.sync_state == CalendarLinkState.MISSING_EXTERNALLY
    assert len(google.create_calls) == creates_before


async def test_connections_do_not_cross_links(
    db_session: AsyncSession,
    google: FakeCalendarProvider,
    microsoft: FakeCalendarProvider,
    calendar_providers: CalendarProviders,
    clock: FrozenClock,
    settings: Settings,
) -> None:
    user, first, _ = await _seed_plan(db_session)
    google_connection = await connect_directly(
        db_session,
        user,
        provider=CalendarProviderName.GOOGLE,
        providers=calendar_providers,
        clock=clock,
        settings=settings,
    )
    microsoft_connection = await connect_directly(
        db_session,
        user,
        provider=CalendarProviderName.MICROSOFT,
        providers=calendar_providers,
        clock=clock,
        settings=settings,
    )

    await _reconcile(
        db_session,
        google_connection,
        providers=calendar_providers,
        clock=clock,
        settings=settings,
    )
    await _reconcile(
        db_session,
        microsoft_connection,
        providers=calendar_providers,
        clock=clock,
        settings=settings,
    )

    assert len(google.events) == 2
    assert len(microsoft.events) == 2
    assert set(google.events).isdisjoint(microsoft.events)

    await db_session.execute(
        delete(AgendaSelection).where(AgendaSelection.agenda_item_id == first.id)
    )
    await db_session.flush()
    await _reconcile(
        db_session,
        google_connection,
        providers=calendar_providers,
        clock=clock,
        settings=settings,
    )

    assert len(google.events) == 1
    assert len(microsoft.events) == 2


async def test_refresh_extends_an_expired_access_token(
    db_session: AsyncSession,
    google: FakeCalendarProvider,
    calendar_providers: CalendarProviders,
    clock: FrozenClock,
    settings: Settings,
) -> None:
    user, _, _ = await _seed_plan(db_session)
    connection = await connect_directly(
        db_session,
        user,
        provider=CalendarProviderName.GOOGLE,
        providers=calendar_providers,
        clock=clock,
        settings=settings,
    )
    connection.expires_at = clock.now() - timedelta(seconds=1)
    await db_session.flush()

    await _reconcile(
        db_session,
        connection,
        providers=calendar_providers,
        clock=clock,
        settings=settings,
    )

    cipher = get_token_cipher(settings)
    assert len(google.events) == 2
    assert connection.access_token_enc is not None
    assert cipher.decrypt(connection.access_token_enc) == google.access_token


async def test_revoked_consent_marks_the_connection_for_reauth(
    db_session: AsyncSession,
    google: FakeCalendarProvider,
    calendar_providers: CalendarProviders,
    clock: FrozenClock,
    settings: Settings,
) -> None:
    user, _, _ = await _seed_plan(db_session)
    connection = await connect_directly(
        db_session,
        user,
        provider=CalendarProviderName.GOOGLE,
        providers=calendar_providers,
        clock=clock,
        settings=settings,
    )
    connection.expires_at = clock.now() - timedelta(seconds=1)
    google.refresh_error = CalendarProviderError(ProviderErrorKind.INVALID_GRANT)

    with pytest.raises(CalendarProviderError):
        await _reconcile(
            db_session,
            connection,
            providers=calendar_providers,
            clock=clock,
            settings=settings,
        )

    assert connection.status == CalendarConnectionStatus.REAUTH_REQUIRED


async def test_retryable_provider_errors_back_off_and_retry(
    db_session: AsyncSession,
    google: FakeCalendarProvider,
    calendar_providers: CalendarProviders,
    clock: FrozenClock,
    settings: Settings,
) -> None:
    user, _, _ = await _seed_plan(db_session)
    await connect_directly(
        db_session,
        user,
        provider=CalendarProviderName.GOOGLE,
        providers=calendar_providers,
        clock=clock,
        settings=settings,
    )
    google.create_error = CalendarProviderError(
        ProviderErrorKind.RATE_LIMITED,
        status_code=429,
        retry_after_seconds=30,
    )
    service = CalendarSyncService(db_session)

    assert await service.process_next(
        providers=calendar_providers,
        clock=clock,
        settings=settings,
    )
    job = await db_session.scalar(select(CalendarSyncJob))
    assert job is not None
    assert job.status == CalendarSyncJobStatus.PENDING
    assert job.run_after > clock.now()

    google.create_error = None
    clock.advance(seconds=31)
    assert await service.process_next(
        providers=calendar_providers,
        clock=clock,
        settings=settings,
    )

    await db_session.flush()
    await db_session.refresh(job)
    assert job.status == CalendarSyncJobStatus.DONE
    assert len(google.events) == 2


async def test_conflict_without_a_known_event_never_creates_a_duplicate(
    db_session: AsyncSession,
    google: FakeCalendarProvider,
    calendar_providers: CalendarProviders,
    clock: FrozenClock,
    settings: Settings,
) -> None:
    user, _, _ = await _seed_plan(db_session)
    await connect_directly(
        db_session,
        user,
        provider=CalendarProviderName.GOOGLE,
        providers=calendar_providers,
        clock=clock,
        settings=settings,
    )
    google.create_error = CalendarProviderError(ProviderErrorKind.CONFLICT, status_code=409)
    service = CalendarSyncService(db_session)

    assert await service.process_next(
        providers=calendar_providers,
        clock=clock,
        settings=settings,
    )

    job = await db_session.scalar(select(CalendarSyncJob))
    assert job is not None
    assert job.status == CalendarSyncJobStatus.FAILED
    assert len(google.events) == 0


async def test_stale_running_job_is_recovered_and_processed(
    db_session: AsyncSession,
    google: FakeCalendarProvider,
    calendar_providers: CalendarProviders,
    clock: FrozenClock,
    settings: Settings,
) -> None:
    user, _, _ = await _seed_plan(db_session)
    await connect_directly(
        db_session,
        user,
        provider=CalendarProviderName.GOOGLE,
        providers=calendar_providers,
        clock=clock,
        settings=settings,
    )
    job = await db_session.scalar(select(CalendarSyncJob))
    assert job is not None
    job.status = CalendarSyncJobStatus.RUNNING
    job.run_after = clock.now() - timedelta(hours=1)
    await db_session.flush()

    service = CalendarSyncService(db_session)
    queued = await service.enqueue_due(now=clock.now(), interval_minutes=15)
    assert queued == 0
    await db_session.refresh(job)
    assert job.status == CalendarSyncJobStatus.PENDING

    assert await service.process_next(
        providers=calendar_providers,
        clock=clock,
        settings=settings,
    )
    await db_session.flush()
    await db_session.refresh(job)
    assert job.status == CalendarSyncJobStatus.DONE
    assert len(google.events) == 2
