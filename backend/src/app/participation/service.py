"""Use cases for event registration and the personal plan."""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.agenda import service as agenda_service
from app.agenda.schemas import AgendaItemRead
from app.core.errors import Forbidden
from app.events import service as events_service
from app.events.schemas import EventSummary
from app.participation import repository
from app.participation.calendar import build_plan_calendar as build_calendar
from app.participation.enums import RegistrationStatus
from app.participation.models import EventRegistration
from app.participation.schemas import RegistrationRead
from app.users import service as users_service
from app.users.models import UserStatus
from app.users.schemas import UserRead


@dataclass(frozen=True)
class RegistrationResult:
    registration: RegistrationRead
    event: EventSummary
    created: bool


def _to_read(registration: EventRegistration) -> RegistrationRead:
    return RegistrationRead.model_validate(registration)


async def register_for_event(
    session: AsyncSession,
    *,
    user: UserRead,
    event_id: UUID,
) -> RegistrationResult:
    """Idempotently register an active user for a published event."""
    if user.status != UserStatus.ACTIVE:
        raise Forbidden("Only active users can register")

    event = await events_service.get_published_event_summary(session, event_id)
    existing = await repository.get_registration(
        session,
        event_id=event.id,
        user_id=user.id,
    )
    if existing is not None and existing.status != RegistrationStatus.CANCELLED:
        return RegistrationResult(
            registration=_to_read(existing),
            event=event,
            created=False,
        )

    if existing is not None:
        existing.status = RegistrationStatus.CONFIRMED
        existing.checked_in_at = None
        await session.flush()
        return RegistrationResult(
            registration=_to_read(existing),
            event=event,
            created=True,
        )

    try:
        async with session.begin_nested():
            registration = await repository.create_registration(
                session,
                event_id=event.id,
                user_id=user.id,
            )
    except IntegrityError:
        existing = await repository.get_registration(
            session,
            event_id=event.id,
            user_id=user.id,
        )
        if existing is None:
            raise
        return RegistrationResult(
            registration=_to_read(existing),
            event=event,
            created=False,
        )

    return RegistrationResult(
        registration=_to_read(registration),
        event=event,
        created=True,
    )


async def cancel_registration(
    session: AsyncSession,
    *,
    user_id: UUID,
    event_id: UUID,
) -> None:
    """Cancel a registration. Repeated calls are harmless."""
    event = await events_service.get_event_summary(session, event_id)
    registration = await repository.get_registration(
        session,
        event_id=event.id,
        user_id=user_id,
    )
    if registration is None:
        return
    registration.status = RegistrationStatus.CANCELLED
    await session.flush()


async def has_active_registration(
    session: AsyncSession,
    *,
    user_id: UUID,
    event_id: UUID,
) -> bool:
    registration = await repository.get_registration(
        session,
        event_id=event_id,
        user_id=user_id,
    )
    return registration is not None and registration.status in (
        RegistrationStatus.CONFIRMED,
        RegistrationStatus.ATTENDED,
    )


async def list_notifiable_attendees(
    session: AsyncSession,
    event_id: UUID,
) -> list[UserRead]:
    """Return active attendees with notifications enabled."""
    user_ids = await repository.list_registered_user_ids(session, event_id)
    return await users_service.list_notifiable_users(session, user_ids)


async def list_day_plan(
    session: AsyncSession,
    *,
    user_id: UUID,
    event_id: UUID,
    day_start: datetime,
    day_end: datetime,
) -> list[AgendaItemRead]:
    """Return exactly the user's selected slots that start on the day."""
    item_ids = await repository.list_selected_agenda_item_ids(session, user_id)
    return await agenda_service.list_planned_items(
        session,
        event_id=event_id,
        item_ids=item_ids,
        start_at=day_start,
        end_at=day_end,
    )


async def list_plan(
    session: AsyncSession,
    *,
    user_id: UUID,
    event_id: UUID,
) -> list[AgendaItemRead]:
    item_ids = await repository.list_selected_agenda_item_ids(session, user_id)
    return await agenda_service.list_planned_items(
        session,
        event_id=event_id,
        item_ids=item_ids,
    )


async def build_plan_calendar(
    session: AsyncSession,
    *,
    user_id: UUID,
    event_id: UUID,
    app_url: str,
    now: datetime | None = None,
) -> tuple[EventSummary, bytes]:
    """Return the plan's event metadata and its .ics document."""
    event = await events_service.get_published_event_summary(session, event_id)
    items = await list_plan(session, user_id=user_id, event_id=event.id)
    return event, build_calendar(event, items, app_url=app_url, now=now)
