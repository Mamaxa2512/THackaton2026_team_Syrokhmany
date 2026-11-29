"""Use cases for event registration and the personal plan."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.agenda.schemas import AgendaItemRead
from app.agenda.service import AgendaService
from app.core.errors import Conflict, Forbidden, NotFound
from app.events.schemas import EventSummary
from app.events.service import EventService
from app.participation.calendar import build_plan_calendar as build_calendar
from app.participation.enums import RegistrationStatus
from app.participation.models import EventFeedback, EventRegistration, FeedbackSessionRating
from app.participation.repository import ParticipationRepository
from app.participation.schemas import (
    AgendaPlanDayRead,
    AgendaPlanRead,
    AgendaSelectionRead,
    CheckInRead,
    CheckInRequest,
    EventFeedbackRead,
    FeedbackSessionRatingRead,
    FeedbackSubmit,
    MyRegistrationList,
    MyRegistrationRead,
    PlanConflictRead,
    RegistrationAttendeeList,
    RegistrationAttendeeRead,
    RegistrationRead,
)
from app.users.models import UserStatus
from app.users.schemas import UserRead
from app.users.service import UserService

CHECK_IN_STATUSES = frozenset(
    {
        RegistrationStatus.CONFIRMED,
        RegistrationStatus.ATTENDED,
    }
)


@dataclass(frozen=True)
class RegistrationResult:
    registration: RegistrationRead
    event: EventSummary
    created: bool


@dataclass(frozen=True)
class SelectionResult:
    selection: AgendaSelectionRead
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

    async def list_active_attendee_ids(self, event_id: UUID) -> list[UUID]:
        """Return the users whose registration for the event is still active."""
        return list(await self._repository.list_registered_user_ids(event_id))

    async def list_attendee_ids(self, event_id: UUID) -> list[UUID]:
        """Return every user with a registration for the event, any status."""
        return list(await self._repository.list_attendee_user_ids(event_id))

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
        feedback_event_ids = await self._repository.list_user_feedback_event_ids(
            user_id,
            [registration.event_id for registration in registrations],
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
                    feedback_submitted=registration.event_id in feedback_event_ids,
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
        checked_in_count = await self._repository.count_checked_in(event_id)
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
                    email=user.email,
                    pass_code=registration.pass_code,
                    status=registration.status,
                    created_at=registration.created_at,
                    checked_in_at=registration.checked_in_at,
                )
            )
        return RegistrationAttendeeList(
            items=items,
            total=total,
            checked_in_count=checked_in_count,
            limit=limit,
            offset=offset,
        )

    async def check_in(
        self,
        event_id: UUID,
        payload: CheckInRequest,
        now: datetime,
    ) -> CheckInRead:
        """Check an attendee in by pass code or registration id, idempotently."""
        registration = await self._find_registration_for_check_in(event_id, payload)
        if registration.status not in CHECK_IN_STATUSES:
            raise Conflict(
                "Registration cannot be checked in",
                code="registration_not_checkinable",
            )
        user = await self._users.get_user(registration.user_id)
        already_checked_in = registration.checked_in_at is not None
        if not already_checked_in:
            registration.checked_in_at = now
            registration.status = RegistrationStatus.ATTENDED
            await self._session.flush()
        return CheckInRead(
            registration_id=registration.id,
            user_id=registration.user_id,
            name=user.name,
            email=user.email,
            pass_code=registration.pass_code,
            status=registration.status,
            checked_in_at=registration.checked_in_at,
            already_checked_in=already_checked_in,
        )

    async def undo_check_in(self, event_id: UUID, registration_id: UUID) -> None:
        """Clear a mistaken check-in and restore the registration to CONFIRMED."""
        registration = await self._repository.get_registration_by_id(
            event_id=event_id,
            registration_id=registration_id,
        )
        if registration is None:
            raise NotFound("Registration not found", code="registration_not_found")
        if registration.checked_in_at is None:
            return
        registration.checked_in_at = None
        registration.status = RegistrationStatus.CONFIRMED
        await self._session.flush()

    async def submit_feedback(
        self,
        event_id: UUID,
        user_id: UUID,
        payload: FeedbackSubmit,
        now: datetime,
    ) -> EventFeedbackRead:
        """Upsert an attendee's post-event feedback after the event has ended."""
        event = await self._events.get_event_summary(event_id)
        if event.end_at > now:
            raise Conflict("Event has not ended yet", code="event_not_ended")
        await self._require_registration(user_id=user_id, event_id=event.id)
        await self._require_event_agenda_items(event.id, payload)

        feedback = await self._repository.get_feedback(event_id=event.id, user_id=user_id)
        if feedback is None:
            try:
                async with self._session.begin_nested():
                    feedback = await self._repository.create_feedback(
                        event_id=event.id,
                        user_id=user_id,
                        overall_rating=payload.overall_rating,
                        venue_rating=payload.venue_rating,
                        comment=payload.comment,
                        submitted_at=now,
                    )
            except IntegrityError as exc:
                raise Conflict(
                    "Feedback already submitted",
                    code="feedback_conflict",
                ) from exc
        else:
            feedback.overall_rating = payload.overall_rating
            feedback.venue_rating = payload.venue_rating
            feedback.comment = payload.comment
            feedback.submitted_at = now
            await self._session.flush()

        await self._repository.delete_feedback_ratings(feedback.id)
        await self._repository.create_feedback_ratings(
            feedback.id,
            [(rating.agenda_item_id, rating.rating) for rating in payload.session_ratings],
        )
        ratings = await self._repository.list_feedback_ratings(feedback.id)
        return self._to_feedback_read(feedback, ratings)

    async def _find_registration_for_check_in(
        self,
        event_id: UUID,
        payload: CheckInRequest,
    ) -> EventRegistration:
        if payload.registration_id is not None:
            registration = await self._repository.get_registration_by_id(
                event_id=event_id,
                registration_id=payload.registration_id,
            )
            if registration is not None:
                return registration
        if payload.pass_code is not None:
            registration = await self._repository.get_registration_by_pass_code(
                event_id=event_id,
                pass_code=payload.pass_code.upper(),
            )
            if registration is not None:
                return registration
        raise NotFound("Registration not found", code="registration_not_found")

    async def _require_event_agenda_items(
        self,
        event_id: UUID,
        payload: FeedbackSubmit,
    ) -> None:
        if not payload.session_ratings:
            return
        item_ids = [rating.agenda_item_id for rating in payload.session_ratings]
        items = await self._agenda.list_items_by_ids(item_ids)
        by_id = {item.id: item for item in items}
        if any(
            by_id.get(item_id) is None or by_id[item_id].event_id != event_id
            for item_id in item_ids
        ):
            raise NotFound("Agenda item not found", code="agenda_item_not_found")

    @staticmethod
    def _to_feedback_read(
        feedback: EventFeedback,
        ratings: Sequence[FeedbackSessionRating],
    ) -> EventFeedbackRead:
        return EventFeedbackRead(
            id=feedback.id,
            event_id=feedback.event_id,
            user_id=feedback.user_id,
            overall_rating=feedback.overall_rating,
            venue_rating=feedback.venue_rating,
            session_ratings=[
                FeedbackSessionRatingRead(
                    agenda_item_id=rating.agenda_item_id,
                    rating=rating.rating,
                )
                for rating in ratings
            ],
            comment=feedback.comment,
            submitted_at=feedback.submitted_at,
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

    async def list_plan_selection_pairs(self) -> list[tuple[UUID, UUID]]:
        """Return every plan selection as a (user_id, agenda_item_id) pair."""
        return list(await self._repository.list_plan_selection_pairs())

    async def list_active_registration_pairs(self) -> set[tuple[UUID, UUID]]:
        """Return active (user_id, event_id) pairs for notification eligibility."""
        return set(await self._repository.list_active_registration_pairs())

    async def has_selection(self, *, user_id: UUID, agenda_item_id: UUID) -> bool:
        selection = await self._repository.get_selection(
            user_id=user_id,
            agenda_item_id=agenda_item_id,
        )
        return selection is not None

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

    async def add_plan_item(
        self,
        *,
        user: UserRead,
        agenda_item_id: UUID,
    ) -> SelectionResult:
        """Idempotently add a slot to the personal plan and report clashes."""
        items = await self._agenda.list_items_by_ids([agenda_item_id])
        if not items:
            raise NotFound("Agenda item not found", code="agenda_item_not_found")
        item = items[0]
        await self._require_registration(user_id=user.id, event_id=item.event_id)

        selection = await self._repository.get_selection(
            user_id=user.id,
            agenda_item_id=agenda_item_id,
        )
        created = selection is None
        if selection is None:
            try:
                async with self._session.begin_nested():
                    selection = await self._repository.create_selection(
                        user_id=user.id,
                        agenda_item_id=agenda_item_id,
                    )
            except IntegrityError:
                existing = await self._repository.get_selection(
                    user_id=user.id,
                    agenda_item_id=agenda_item_id,
                )
                if existing is None:
                    raise
                selection = existing
                created = False

        conflicts = await self._conflicts_for(
            user_id=user.id,
            event_id=item.event_id,
            agenda_item_id=agenda_item_id,
        )
        return SelectionResult(
            selection=AgendaSelectionRead(
                id=selection.id,
                event_id=item.event_id,
                agenda_item_id=selection.agenda_item_id,
                created_at=selection.created_at,
                item=item,
                conflicts=conflicts,
            ),
            created=created,
        )

    async def remove_plan_item(
        self,
        *,
        user_id: UUID,
        agenda_item_id: UUID,
    ) -> None:
        """Remove a slot from the personal plan. Repeated calls are harmless."""
        await self._repository.delete_selection(
            user_id=user_id,
            agenda_item_id=agenda_item_id,
        )

    async def get_plan(
        self,
        *,
        user: UserRead,
        event_id: UUID,
    ) -> AgendaPlanRead:
        """Return the user's plan for one event, grouped by local day."""
        event = await self._events.get_event_summary(event_id)
        await self._require_registration(user_id=user.id, event_id=event.id)

        selections = await self._repository.list_user_selections(user.id)
        item_ids = [selection.agenda_item_id for selection in selections]
        items = await self._agenda.list_planned_items(
            event_id=event.id,
            item_ids=item_ids,
        )
        by_id = {item.id: item for item in items}
        conflicts = self._plan_conflicts(items)
        reads = [
            AgendaSelectionRead(
                id=selection.id,
                event_id=event.id,
                agenda_item_id=selection.agenda_item_id,
                created_at=selection.created_at,
                item=by_id[selection.agenda_item_id],
                conflicts=conflicts.get(selection.agenda_item_id, []),
            )
            for selection in selections
            if selection.agenda_item_id in by_id
        ]
        return AgendaPlanRead(
            event_id=event.id,
            timezone=event.timezone,
            days=self._group_by_day(reads, event.timezone),
        )

    async def _require_registration(self, *, user_id: UUID, event_id: UUID) -> None:
        if not await self.has_active_registration(user_id=user_id, event_id=event_id):
            raise Forbidden(
                "Event registration required",
                code="event_registration_required",
            )

    async def _conflicts_for(
        self,
        *,
        user_id: UUID,
        event_id: UUID,
        agenda_item_id: UUID,
    ) -> list[PlanConflictRead]:
        items = await self.list_plan(user_id=user_id, event_id=event_id)
        return self._plan_conflicts(items).get(agenda_item_id, [])

    @staticmethod
    def _item_bounds(item: AgendaItemRead) -> tuple[datetime, datetime]:
        return item.time_slot.start_at, item.time_slot.end_at

    @staticmethod
    def _plan_conflicts(
        items: Sequence[AgendaItemRead],
    ) -> dict[UUID, list[PlanConflictRead]]:
        """Report half-open interval overlaps per item, never blocking a selection."""
        bounds = {item.id: ParticipationService._item_bounds(item) for item in items}
        conflicts: dict[UUID, list[PlanConflictRead]] = {}
        for item in items:
            start_at, end_at = bounds[item.id]
            clashes: list[PlanConflictRead] = []
            for other in items:
                if other.id == item.id:
                    continue
                other_start, other_end = bounds[other.id]
                if start_at < other_end and other_start < end_at:
                    clashes.append(
                        PlanConflictRead(
                            agenda_item_id=other.id,
                            title=other.title,
                            start_at=other_start,
                            end_at=other_end,
                        )
                    )
            clashes.sort(key=lambda clash: (clash.start_at, clash.title, clash.agenda_item_id))
            conflicts[item.id] = clashes
        return conflicts

    @staticmethod
    def _group_by_day(
        selections: Sequence[AgendaSelectionRead],
        timezone: str,
    ) -> list[AgendaPlanDayRead]:
        zone = ZoneInfo(timezone)
        grouped: dict[date, list[AgendaSelectionRead]] = {}
        for selection in selections:
            start_at = selection.item.time_slot.start_at
            grouped.setdefault(start_at.astimezone(zone).date(), []).append(selection)

        days: list[AgendaPlanDayRead] = []
        for local_date in sorted(grouped):
            entries = grouped[local_date]
            entries.sort(key=ParticipationService._selection_sort_key)
            days.append(AgendaPlanDayRead(date=local_date, items=entries))
        return days

    @staticmethod
    def _selection_sort_key(
        selection: AgendaSelectionRead,
    ) -> tuple[datetime, str, UUID]:
        return (
            selection.item.time_slot.start_at,
            selection.item.title,
            selection.item.id,
        )
