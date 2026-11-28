"""Use cases for event registration and the personal plan."""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.agenda.schemas import AgendaItemRead
from app.agenda.service import AgendaService
from app.core.errors import Forbidden
from app.events.schemas import EventSummary
from app.events.service import EventService
from app.participation.calendar import build_plan_calendar as build_calendar
from app.participation.enums import RegistrationStatus
from app.participation.models import EventRegistration
from app.participation.repository import ParticipationRepository
from app.participation.schemas import (
    MyRegistrationList,
    MyRegistrationRead,
    RegistrationAttendeeList,
    RegistrationAttendeeRead,
    RegistrationRead,
)
from app.users.models import UserStatus
from app.users.schemas import UserRead
from app.users.service import UserService


@dataclass(frozen=True)
class RegistrationResult:
    registration: RegistrationRead
    event: EventSummary
    created: bool


class ParticipationService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._repository = ParticipationRepository(session)
        self._events = EventService(session)
        self._agenda = AgendaService(session)
        self._users = UserService(session)

    @staticmethod
    def _to_read(registration: EventRegistration) -> RegistrationRead:
        return RegistrationRead.model_validate(registration)

    async def register_for_event(
        self,
        *,
        user: UserRead,
        event_id: UUID,
    ) -> RegistrationResult:
        """Idempotently register an active user for a published event."""
        if user.status != UserStatus.ACTIVE:
            raise Forbidden("Only active users can register")

        event = await self._events.get_published_event_summary(event_id)
        existing = await self._repository.get_registration(
            event_id=event.id,
            user_id=user.id,
        )
        if existing is not None and existing.status != RegistrationStatus.CANCELLED:
            return RegistrationResult(
                registration=self._to_read(existing),
                event=event,
                created=False,
            )

        if existing is not None:
            existing.status = RegistrationStatus.CONFIRMED
            existing.checked_in_at = None
            await self._session.flush()
            return RegistrationResult(
                registration=self._to_read(existing),
                event=event,
                created=True,
            )

        try:
            async with self._session.begin_nested():
                registration = await self._repository.create_registration(
                    event_id=event.id,
                    user_id=user.id,
                )
        except IntegrityError:
            existing = await self._repository.get_registration(
                event_id=event.id,
                user_id=user.id,
            )
            if existing is None:
                raise
            return RegistrationResult(
                registration=self._to_read(existing),
                event=event,
                created=False,
            )

        return RegistrationResult(
            registration=self._to_read(registration),
            event=event,
            created=True,
        )

    async def cancel_registration(
        self,
        *,
        user_id: UUID,
        event_id: UUID,
    ) -> None:
        """Cancel a registration. Repeated calls are harmless."""
        event = await self._events.get_event_summary(event_id)
        registration = await self._repository.get_registration(
            event_id=event.id,
            user_id=user_id,
        )
        if registration is None:
            return
        registration.status = RegistrationStatus.CANCELLED
        await self._session.flush()

    async def has_active_registration(
        self,
        *,
        user_id: UUID,
        event_id: UUID,
    ) -> bool:
        registration = await self._repository.get_registration(
            event_id=event_id,
            user_id=user_id,
        )
        return registration is not None and registration.status in (
            RegistrationStatus.CONFIRMED,
            RegistrationStatus.ATTENDED,
        )

    async def list_notifiable_attendees(
        self,
        event_id: UUID,
    ) -> list[UserRead]:
        """Return active attendees with notifications enabled."""
        user_ids = await self._repository.list_registered_user_ids(event_id)
        return await self._users.list_notifiable_users(user_ids)

    async def list_my_registrations(
        self,
        user_id: UUID,
        *,
        limit: int,
        offset: int,
    ) -> MyRegistrationList:
        """List the user's registrations, newest first, with their events."""
        registrations, total = await self._repository.list_user_registrations(
            user_id,
            limit=limit,
            offset=offset,
        )
        events = await self._events.list_event_summaries(
            [registration.event_id for registration in registrations]
        )
        items: list[MyRegistrationRead] = []
        for registration in registrations:
            event = events.get(registration.event_id)
            if event is None:  # pragma: no cover - deleting an event cascades
                continue
            items.append(
                MyRegistrationRead(
                    **self._to_read(registration).model_dump(),
                    event=event,
                )
            )
        return MyRegistrationList(
            items=items,
            total=total,
            limit=limit,
            offset=offset,
        )

    async def list_event_attendees(
        self,
        event_id: UUID,
        *,
        limit: int,
        offset: int,
    ) -> RegistrationAttendeeList:
        """List attendees of one event; the caller has already checked access."""
        registrations, total = await self._repository.list_event_registrations(
            event_id,
            limit=limit,
            offset=offset,
        )
        users = await self._users.list_users(
            [registration.user_id for registration in registrations]
        )
        by_id = {user.id: user for user in users}
        items: list[RegistrationAttendeeRead] = []
        for registration in registrations:
            user = by_id.get(registration.user_id)
            if user is None:  # pragma: no cover - deleting a user cascades
                continue
            items.append(
                RegistrationAttendeeRead(
                    registration_id=registration.id,
                    user_id=registration.user_id,
                    name=user.name,
                    status=registration.status,
                    created_at=registration.created_at,
                    checked_in_at=registration.checked_in_at,
                )
            )
        return RegistrationAttendeeList(
            items=items,
            total=total,
            limit=limit,
            offset=offset,
        )

    async def list_day_plan(
        self,
        *,
        user_id: UUID,
        event_id: UUID,
        day_start: datetime,
        day_end: datetime,
    ) -> list[AgendaItemRead]:
        """Return exactly the user's selected slots that start on the day."""
        item_ids = await self._repository.list_selected_agenda_item_ids(user_id)
        return await self._agenda.list_planned_items(
            event_id=event_id,
            item_ids=item_ids,
            start_at=day_start,
            end_at=day_end,
        )

    async def list_plan(
        self,
        *,
        user_id: UUID,
        event_id: UUID,
    ) -> list[AgendaItemRead]:
        item_ids = await self._repository.list_selected_agenda_item_ids(user_id)
        return await self._agenda.list_planned_items(
            event_id=event_id,
            item_ids=item_ids,
        )

    async def list_plan_items(self, user_id: UUID) -> list[AgendaItemRead]:
        """Return every selected slot across events, for calendar sync."""
        item_ids = await self._repository.list_selected_agenda_item_ids(user_id)
        return await self._agenda.list_items_by_ids(item_ids)

    async def build_plan_calendar(
        self,
        *,
        user_id: UUID,
        event_id: UUID,
        app_url: str,
        now: datetime | None = None,
    ) -> tuple[EventSummary, bytes]:
        """Return the plan's event metadata and its .ics document."""
        event = await self._events.get_published_event_summary(event_id)
        items = await self.list_plan(user_id=user_id, event_id=event.id)
        return event, build_calendar(event, items, app_url=app_url, now=now)
