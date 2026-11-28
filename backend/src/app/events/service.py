"""Use cases for the public catalog, venues and organizer-owned events."""

from collections.abc import Sequence
from datetime import UTC, date, datetime, time, timedelta
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

from slugify import slugify
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import Conflict, Forbidden, NotFound, Validation
from app.events.enums import EventStatus, EventType, EventVisibility
from app.events.models import Event, EventPerk, Venue
from app.events.repository import EventPerkRepository, EventRepository, VenueRepository
from app.events.schemas import (
    EventCreate,
    EventList,
    EventPerkCreate,
    EventPerkList,
    EventPerkRead,
    EventPerkUpdate,
    EventSummary,
    EventUpdate,
    PublicEvent,
    VenueCreate,
    VenueList,
    VenueRead,
)
from app.organizers.enums import EventRole, OrganizerRole
from app.organizers.schemas import (
    EventStaffCreate,
    EventStaffList,
    EventStaffMemberRead,
    EventStaffUpdate,
    OrganizerSummary,
)
from app.organizers.service import OrganizerService
from app.users.schemas import UserRead

MANAGE_ROLES = frozenset({OrganizerRole.OWNER, OrganizerRole.ADMIN, OrganizerRole.MANAGER})
ALL_ROLES = frozenset(OrganizerRole)
NULLABLE_UPDATE_FIELDS = frozenset({"venue_id"})
PERK_NULLABLE_UPDATE_FIELDS = frozenset(
    {
        "description",
        "image_url",
        "sizes",
        "note",
        "location_note",
        "available_from",
        "available_until",
    }
)


class EventService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._repository = EventRepository(session)
        self._venues = VenueRepository(session)
        self._organizers = OrganizerService(session)

    @staticmethod
    def _to_summary(event: Event) -> EventSummary:
        return EventSummary(
            id=event.id,
            slug=event.slug,
            title=event.title,
            description=event.description,
            type=event.type,
            status=event.status,
            visibility=event.visibility,
            start_at=event.start_at,
            end_at=event.end_at,
            timezone=event.timezone,
            default_language=event.default_language,
            registration_required=event.registration_required,
            organizer=OrganizerSummary.model_validate(event.organizer),
            venue=(VenueRead.model_validate(event.venue) if event.venue is not None else None),
        )

    async def list_public_events(
        self,
        *,
        event_type: EventType | None,
        event_date: date | None,
        limit: int,
        offset: int,
    ) -> EventList:
        events, total = await self._repository.list_public_events(
            event_type=event_type,
            event_date=event_date,
            limit=limit,
            offset=offset,
        )
        return EventList(
            items=[self._to_summary(event) for event in events],
            total=total,
            limit=limit,
            offset=offset,
        )

    async def get_public_event(self, slug: str) -> PublicEvent:
        event = await self._repository.get_public_event_by_slug(slug)
        if event is None:
            raise NotFound("Event not found")

        perks = await self._repository.list_active_perks(event.id)
        return PublicEvent(
            **self._to_summary(event).model_dump(),
            perks=[EventPerkRead.model_validate(perk) for perk in perks],
        )

    async def get_event_summary(self, event_id: UUID) -> EventSummary:
        """Return the catalog view of one event by id."""
        event = await self._repository.get_event_by_id(event_id)
        if event is None:
            raise NotFound("Event not found", code="event_not_found")
        return self._to_summary(event)

    async def require_event_access(self, event_id: UUID, user: UserRead) -> EventSummary:
        """Allow active organizer members and lead/staff assigned to this event."""
        event = await self.get_event_summary(event_id)
        try:
            await self._organizers.require_role(event.organizer.id, user, ALL_ROLES)
        except Forbidden:
            await self._organizers.require_event_role(
                event_id,
                user,
                frozenset({EventRole.LEAD, EventRole.STAFF}),
                organizer_id=event.organizer.id,
            )
        return event

    async def require_event_manager(self, event_id: UUID, user: UserRead) -> EventSummary:
        event = await self.get_event_summary(event_id)
        await self._organizers.require_role(event.organizer.id, user, MANAGE_ROLES)
        return event

    async def list_event_staff(
        self,
        event_id: UUID,
        user: UserRead,
        *,
        limit: int,
        offset: int,
    ) -> EventStaffList:
        event = await self.require_event_access(event_id, user)
        return await self._organizers.list_event_staff(
            event.organizer.id,
            event_id,
            limit,
            offset,
        )

    async def add_event_staff(
        self,
        event_id: UUID,
        payload: EventStaffCreate,
        user: UserRead,
        now: datetime,
    ) -> EventStaffMemberRead:
        event = await self.get_event_summary(event_id)
        await self._organizers.require_role(event.organizer.id, user, MANAGE_ROLES)
        return await self._organizers.add_event_staff(event_id, payload, now)

    async def remove_event_staff(
        self,
        event_id: UUID,
        user_id: UUID,
        user: UserRead,
    ) -> None:
        event = await self.get_event_summary(event_id)
        await self._organizers.require_role(event.organizer.id, user, MANAGE_ROLES)
        await self._organizers.remove_event_staff(event_id, user_id)

    async def update_event_staff(
        self,
        event_id: UUID,
        user_id: UUID,
        payload: EventStaffUpdate,
        user: UserRead,
        now: datetime,
    ) -> EventStaffMemberRead:
        event = await self.get_event_summary(event_id)
        if "role_label" in payload.model_fields_set:
            await self._organizers.require_role(event.organizer.id, user, MANAGE_ROLES)
        else:
            try:
                await self._organizers.require_role(event.organizer.id, user, MANAGE_ROLES)
            except Forbidden:
                await self._organizers.require_event_role(
                    event_id,
                    user,
                    frozenset({EventRole.LEAD}),
                    organizer_id=event.organizer.id,
                )
        return await self._organizers.set_event_staff_presence(
            event.organizer.id,
            event_id,
            user_id,
            checked_in=payload.checked_in,
            now=now,
            role_label=payload.role_label,
            update_role_label="role_label" in payload.model_fields_set,
        )

    async def set_my_event_staff_presence(
        self,
        event_id: UUID,
        user: UserRead,
        *,
        checked_in: bool,
        now: datetime,
    ) -> EventStaffMemberRead | None:
        event = await self.get_event_summary(event_id)
        try:
            await self._organizers.require_role(event.organizer.id, user, ALL_ROLES)
        except Forbidden:
            await self._organizers.require_event_role(
                event_id,
                user,
                frozenset(EventRole),
                organizer_id=event.organizer.id,
            )
        return await self._organizers.set_my_event_staff_presence(
            event.organizer.id,
            event_id,
            user,
            checked_in=checked_in,
            now=now,
        )

    async def ensure_room_in_event(self, event_id: UUID, room_id: UUID) -> None:
        """Reject a room that is missing or belongs to another event's venue."""
        event = await self._repository.get_event(event_id)
        if event is None:
            raise NotFound("Event not found", code="event_not_found")
        room = await self._repository.get_room(room_id)
        if room is None or event.venue_id is None or room.venue_id != event.venue_id:
            raise Validation(
                "Room does not belong to the event venue",
                code="unknown_room",
            )

    async def list_event_summaries(self, event_ids: Sequence[UUID]) -> dict[UUID, EventSummary]:
        """Return catalog views of several events, keyed by id."""
        events = await self._repository.list_events_by_ids(event_ids)
        return {event.id: self._to_summary(event) for event in events}

    async def get_published_event_summary(self, event_id: UUID) -> EventSummary:
        """Return an event that can accept registrations and notifications."""
        event = await self.get_event_summary(event_id)
        if event.status != EventStatus.PUBLISHED:
            raise NotFound("Event not found")
        return event

    async def list_events_for_day(self, day: date) -> list[EventSummary]:
        """Return published events whose local date range covers `day`.

        The broad UTC window covers every possible timezone offset; the exact
        check is done in the event's own timezone.
        """
        broad_start = datetime.combine(day - timedelta(days=1), time.min, tzinfo=UTC)
        broad_end = datetime.combine(day + timedelta(days=2), time.min, tzinfo=UTC)
        events = await self._repository.list_events_overlapping(
            start_at=broad_start,
            end_at=broad_end,
        )

        result: list[EventSummary] = []
        for event in events:
            zone = ZoneInfo(event.timezone)
            local_start = event.start_at.astimezone(zone)
            local_end = (event.end_at - timedelta(microseconds=1)).astimezone(zone)
            if local_start.date() <= day <= local_end.date():
                result.append(self._to_summary(event))
        return result

    @staticmethod
    def _base_slug(title: str) -> str:
        return slugify(title, max_length=150) or "event"

    async def _unique_slug(self, title: str) -> str:
        base = self._base_slug(title)
        if not await self._repository.slug_exists(base):
            return base
        for suffix in range(2, 52):
            candidate = f"{base}-{suffix}"
            if not await self._repository.slug_exists(candidate):
                return candidate
        return f"{base}-{uuid4().hex[:6]}"

    async def _ensure_venue_exists(self, venue_id: UUID | None) -> None:
        if venue_id is None:
            return
        if await self._venues.get_venue(venue_id) is None:
            raise Validation("Venue not found", code="unknown_venue")

    async def create_event(
        self,
        organizer_id: UUID,
        payload: EventCreate,
        user: UserRead,
    ) -> EventSummary:
        await self._organizers.require_role(organizer_id, user, MANAGE_ROLES)
        await self._ensure_venue_exists(payload.venue_id)

        data = payload.model_dump()
        explicit_slug = data.pop("slug")
        slug = explicit_slug or await self._unique_slug(payload.title)

        for attempt in range(2):
            event = Event(
                organizer_id=organizer_id,
                created_by_id=user.id,
                slug=slug,
                status=EventStatus.DRAFT,
                **data,
            )
            try:
                async with self._session.begin_nested():
                    await self._repository.add_event(event)
            except IntegrityError as exc:
                if explicit_slug is not None or attempt == 1:
                    raise Conflict(
                        "Event slug is already in use",
                        code="event_slug_conflict",
                    ) from exc
                slug = f"{self._base_slug(payload.title)[:150]}-{uuid4().hex[:6]}"
                continue
            break
        else:  # pragma: no cover - the retry above always breaks or raises
            raise Conflict("Event slug is already in use", code="event_slug_conflict")

        created = await self._repository.get_team_event(organizer_id, event.id)
        if created is None:  # pragma: no cover - the row was just flushed
            raise NotFound("Event not found", code="event_not_found")
        return self._to_summary(created)

    async def get_team_event(
        self,
        organizer_id: UUID,
        event_id: UUID,
        user: UserRead,
    ) -> EventSummary:
        await self._organizers.require_role(organizer_id, user, ALL_ROLES)
        event = await self._repository.get_team_event(organizer_id, event_id)
        if event is None:
            raise NotFound("Event not found", code="event_not_found")
        return self._to_summary(event)

    @staticmethod
    def _check_transition(current: EventStatus, target: EventStatus) -> None:
        if current == target:
            return
        allowed = {
            (EventStatus.DRAFT, EventStatus.PUBLISHED),
            (EventStatus.PUBLISHED, EventStatus.CANCELLED),
        }
        if (current, target) not in allowed:
            raise Conflict(
                f"Cannot change status from {current.value} to {target.value}",
                code="event_status_transition",
            )

    @staticmethod
    def _reject_explicit_null(data: dict[str, object]) -> None:
        for field, value in data.items():
            if value is None and field not in NULLABLE_UPDATE_FIELDS:
                raise Validation(f"{field} cannot be null")

    async def update_event(
        self,
        event_id: UUID,
        payload: EventUpdate,
        user: UserRead,
        now: datetime,
    ) -> EventSummary:
        event = await self._repository.get_event(event_id, lock=True)
        if event is None:
            raise NotFound("Event not found", code="event_not_found")
        await self._organizers.require_role(event.organizer_id, user, MANAGE_ROLES)
        if event.status == EventStatus.CANCELLED:
            raise Conflict("Cancelled events cannot be edited", code="event_cancelled")

        data = payload.model_dump(exclude_unset=True)
        self._reject_explicit_null(data)

        status = data.pop("status", None)
        target_status = status if isinstance(status, EventStatus) else event.status
        new_start = data.get("start_at", event.start_at)
        new_end = data.get("end_at", event.end_at)
        new_visibility = data.get("visibility", event.visibility)

        if new_end <= new_start:
            raise Validation("endAt must be after startAt")
        if "slug" in data and data["slug"] != event.slug and event.status != EventStatus.DRAFT:
            raise Conflict("Event slug can only change in DRAFT", code="event_slug_locked")

        self._check_transition(event.status, target_status)
        if target_status == EventStatus.PUBLISHED:
            if event.status == EventStatus.DRAFT and new_end <= now:
                raise Conflict(
                    "An ended event cannot be published",
                    code="event_already_ended",
                )
            if new_visibility == EventVisibility.PRIVATE:
                raise Conflict(
                    "A published event cannot be private",
                    code="event_private_visibility",
                )

        if "venue_id" in data:
            await self._ensure_venue_exists(data["venue_id"])

        for field, value in data.items():
            setattr(event, field, value)
        if status is not None:
            event.status = status

        try:
            async with self._session.begin_nested():
                await self._session.flush()
        except IntegrityError as exc:
            raise Conflict("Event slug is already in use", code="event_slug_conflict") from exc

        refreshed = await self._repository.get_event(event_id)
        if refreshed is None:  # pragma: no cover - the row was just flushed
            raise NotFound("Event not found", code="event_not_found")
        return self._to_summary(refreshed)

    async def delete_event(
        self,
        event_id: UUID,
        user: UserRead,
    ) -> None:
        event = await self._repository.get_event(event_id, lock=True)
        if event is None:
            raise NotFound("Event not found", code="event_not_found")
        await self._organizers.require_role(event.organizer_id, user, MANAGE_ROLES)
        if event.status != EventStatus.DRAFT:
            raise Conflict("Only drafts can be deleted", code="event_not_deletable")
        await self._repository.delete_event(event)
        await self._session.flush()

    async def list_my_events(
        self,
        user: UserRead,
        *,
        organizer_id: UUID | None,
        limit: int,
        offset: int,
    ) -> EventList:
        self._organizers.require_active(user)
        organizer_ids = await self._organizers.list_member_organizer_ids(user.id)
        if organizer_id is not None:
            organizer_ids = [item for item in organizer_ids if item == organizer_id]
        if not organizer_ids:
            return EventList(items=[], total=0, limit=limit, offset=offset)

        events, total = await self._repository.list_events_for_organizers(
            organizer_ids, limit=limit, offset=offset
        )
        return EventList(
            items=[self._to_summary(event) for event in events],
            total=total,
            limit=limit,
            offset=offset,
        )


class EventPerkService:
    """Manage and read the on-site perks of a single event."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._events = EventRepository(session)
        self._perks = EventPerkRepository(session)
        self._organizers = OrganizerService(session)

    @staticmethod
    def _to_read(perk: EventPerk) -> EventPerkRead:
        return EventPerkRead.model_validate(perk)

    @staticmethod
    def _check_window(available_from: datetime | None, available_until: datetime | None) -> None:
        if (
            available_from is not None
            and available_until is not None
            and available_until <= available_from
        ):
            raise Validation("availableUntil must be after availableFrom")

    @staticmethod
    def _ensure_editable(event: Event) -> None:
        if event.status == EventStatus.CANCELLED:
            raise Conflict("Cancelled events cannot be edited", code="event_cancelled")

    async def _managed_event(self, event_id: UUID, user: UserRead) -> Event:
        event = await self._events.get_event(event_id)
        if event is None:
            raise NotFound("Event not found", code="event_not_found")
        await self._organizers.require_role(event.organizer_id, user, MANAGE_ROLES)
        return event

    async def _managed_perk(self, event_id: UUID, perk_id: UUID) -> EventPerk:
        perk = await self._perks.get_perk(event_id, perk_id)
        if perk is None:
            raise NotFound("Perk not found", code="perk_not_found")
        return perk

    async def list_perks(
        self,
        event_id: UUID,
        user: UserRead,
        *,
        limit: int,
        offset: int,
    ) -> EventPerkList:
        await self._managed_event(event_id, user)
        perks, total = await self._perks.list_perks(event_id, limit=limit, offset=offset)
        return EventPerkList(
            items=[self._to_read(perk) for perk in perks],
            total=total,
            limit=limit,
            offset=offset,
        )

    async def get_perk(
        self,
        event_id: UUID,
        perk_id: UUID,
        user: UserRead,
    ) -> EventPerkRead:
        await self._managed_event(event_id, user)
        perk = await self._managed_perk(event_id, perk_id)
        return self._to_read(perk)

    async def create_perk(
        self,
        event_id: UUID,
        payload: EventPerkCreate,
        user: UserRead,
    ) -> EventPerkRead:
        event = await self._managed_event(event_id, user)
        self._ensure_editable(event)
        self._check_window(payload.available_from, payload.available_until)
        perk = EventPerk(event_id=event.id, **payload.model_dump())
        await self._perks.add_perk(perk)
        return self._to_read(perk)

    async def update_perk(
        self,
        event_id: UUID,
        perk_id: UUID,
        payload: EventPerkUpdate,
        user: UserRead,
    ) -> EventPerkRead:
        event = await self._managed_event(event_id, user)
        self._ensure_editable(event)
        perk = await self._managed_perk(event_id, perk_id)

        data = payload.model_dump(exclude_unset=True)
        for field, value in data.items():
            if value is None and field not in PERK_NULLABLE_UPDATE_FIELDS:
                raise Validation(f"{field} cannot be null")

        self._check_window(
            data.get("available_from", perk.available_from),
            data.get("available_until", perk.available_until),
        )
        if data.get("sizes") is not None:
            data["sizes"] = list(data["sizes"])

        for field, value in data.items():
            setattr(perk, field, value)
        await self._session.flush()
        return self._to_read(perk)

    async def delete_perk(
        self,
        event_id: UUID,
        perk_id: UUID,
        user: UserRead,
    ) -> None:
        event = await self._managed_event(event_id, user)
        self._ensure_editable(event)
        perk = await self._managed_perk(event_id, perk_id)
        await self._perks.delete_perk(perk)
        await self._session.flush()


class VenueService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._repository = VenueRepository(session)
        self._organizers = OrganizerService(session)

    async def list_venues(self, *, limit: int, offset: int) -> VenueList:
        venues, total = await self._repository.list_venues(limit=limit, offset=offset)
        return VenueList(
            items=[VenueRead.model_validate(venue) for venue in venues],
            total=total,
            limit=limit,
            offset=offset,
        )

    async def create_venue(
        self,
        payload: VenueCreate,
        user: UserRead,
    ) -> VenueRead:
        self._organizers.require_active(user)
        venue = Venue(**payload.model_dump())
        try:
            async with self._session.begin_nested():
                await self._repository.add_venue(venue)
        except IntegrityError as exc:
            raise Conflict("Venue already exists", code="venue_conflict") from exc
        return VenueRead.model_validate(venue)
