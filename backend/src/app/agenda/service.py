"""Use cases for the public event program and its management."""

from collections.abc import Sequence
from datetime import datetime
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.agenda.enums import AgendaItemType, SpeakerRole
from app.agenda.models import AgendaItem, Session, SessionSpeaker, Speaker, TimeSlot
from app.agenda.repository import AgendaRepository
from app.agenda.schemas import (
    AgendaItemCreate,
    AgendaItemList,
    AgendaItemRead,
    AgendaItemUpdate,
    EventSpeechList,
    EventSpeechRead,
    PublicEventDetail,
    RoomRead,
    SessionCreate,
    SessionUpdate,
    SpeakerAssignment,
    SpeakerAssignmentCreate,
    SpeakerCreate,
    SpeakerList,
    SpeakerRead,
    SpeakerUpdate,
    TimeSlotRead,
    TimeSlotUpdate,
    TrackRead,
)
from app.core.errors import Conflict, NotFound, Validation
from app.events.enums import EventStatus
from app.events.schemas import EventSummary
from app.events.service import MANAGE_ROLES, EventService
from app.organizers.service import OrganizerService
from app.users.schemas import UserRead

NON_NULL_SESSION_FIELDS = frozenset({"format", "status", "language"})


class AgendaService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._repository = AgendaRepository(session)
        self._events = EventService(session)
        self._organizers = OrganizerService(session)

    @staticmethod
    def _to_assignments(session: Session) -> list[SpeakerAssignment]:
        return [
            SpeakerAssignment(
                speaker=SpeakerRead.model_validate(link.speaker),
                role=link.role,
            )
            for link in sorted(
                session.speaker_links,
                key=lambda link: (link.speaker.name, link.role.value),
            )
        ]

    @staticmethod
    def _to_agenda_item(item: AgendaItem) -> AgendaItemRead:
        session = item.session
        return AgendaItemRead(
            id=item.id,
            event_id=item.event_id,
            title=item.title,
            type=item.type,
            order=item.order,
            time_slot=TimeSlotRead.model_validate(item.time_slot),
            description=session.description if session is not None else None,
            format=session.format if session is not None else None,
            status=session.status if session is not None else None,
            language=session.language if session is not None else None,
            online_url=session.online_url if session is not None else None,
            room=(
                RoomRead.model_validate(session.room)
                if session is not None and session.room is not None
                else None
            ),
            track=(
                TrackRead.model_validate(session.track)
                if session is not None and session.track is not None
                else None
            ),
            speakers=(AgendaService._to_assignments(session) if session is not None else []),
        )

    @staticmethod
    def _to_event_speech(item: AgendaItem) -> EventSpeechRead:
        agenda_item = AgendaService._to_agenda_item(item)
        return EventSpeechRead(
            **agenda_item.model_dump(),
            speech_text=item.session.speech_text if item.session is not None else None,
        )

    async def _managed_event(
        self,
        event_id: UUID,
        user: UserRead,
        *,
        editable: bool = False,
    ) -> EventSummary:
        event = await self._events.get_event_summary(event_id)
        await self._organizers.require_role(event.organizer.id, user, MANAGE_ROLES)
        if editable and event.status == EventStatus.CANCELLED:
            raise Conflict("Cancelled events cannot be edited", code="event_cancelled")
        return event

    async def _managed_item(self, event_id: UUID, item_id: UUID) -> AgendaItem:
        item = await self._repository.get_manage_item(event_id, item_id)
        if item is None:
            raise NotFound("Agenda item not found", code="agenda_item_not_found")
        return item

    async def ensure_item_in_event(self, event_id: UUID, item_id: UUID) -> None:
        """Reject an agenda item that is missing or belongs to another event."""
        if await self._repository.get_manage_item(event_id, item_id) is None:
            raise NotFound("Agenda item not found", code="agenda_item_not_found")

    async def _managed_session(self, session_id: UUID, user: UserRead) -> Session:
        self._organizers.require_active(user)
        session = await self._repository.get_session(session_id)
        if session is None:
            raise NotFound("Session not found", code="session_not_found")
        return session

    async def _validate_track(self, event_id: UUID, track_id: UUID | None) -> None:
        if track_id is None:
            return
        if await self._repository.get_track(event_id, track_id) is None:
            raise Validation("Track does not belong to the event", code="unknown_track")

    async def _validate_room(self, event_id: UUID, room_id: UUID | None) -> None:
        if room_id is None:
            return
        await self._events.ensure_room_in_event(event_id, room_id)

    @staticmethod
    def _build_session(payload: SessionCreate | None) -> Session:
        data = payload.model_dump(exclude_none=True) if payload is not None else {}
        return Session(**data)

    async def get_public_event_detail(self, slug: str) -> PublicEventDetail:
        event = await self._events.get_public_event(slug)
        agenda_items = await self._repository.list_public_agenda(event.id)
        return PublicEventDetail(
            **event.model_dump(),
            agenda=[self._to_agenda_item(item) for item in agenda_items],
        )

    async def list_public_agenda_item_ids(self, event_id: UUID) -> list[UUID]:
        """Return agenda items visible on the public event page."""
        return list(await self._repository.list_public_agenda_item_ids(event_id))

    async def list_planned_items(
        self,
        *,
        event_id: UUID,
        item_ids: Sequence[UUID],
        start_at: datetime | None = None,
        end_at: datetime | None = None,
    ) -> list[AgendaItemRead]:
        """Load the selected agenda items, optionally limited to a local day."""
        items = await self._repository.list_agenda_by_ids(
            event_id=event_id,
            item_ids=item_ids,
            start_at=start_at,
            end_at=end_at,
        )
        return [self._to_agenda_item(item) for item in items]

    async def list_agenda_items(
        self,
        event_id: UUID,
        user: UserRead,
        *,
        limit: int,
        offset: int,
    ) -> AgendaItemList:
        await self._managed_event(event_id, user)
        items, total = await self._repository.list_manage_agenda(
            event_id,
            limit=limit,
            offset=offset,
        )
        return AgendaItemList(
            items=[self._to_agenda_item(item) for item in items],
            total=total,
            limit=limit,
            offset=offset,
        )

    async def list_event_speeches(
        self,
        event_id: UUID,
        user: UserRead,
        *,
        limit: int,
        offset: int,
    ) -> EventSpeechList:
        await self._events.require_event_access(event_id, user)
        items, total = await self._repository.list_event_speeches(
            event_id,
            limit=limit,
            offset=offset,
        )
        return EventSpeechList(
            items=[self._to_event_speech(item) for item in items],
            total=total,
            limit=limit,
            offset=offset,
        )

    async def get_agenda_item(
        self,
        event_id: UUID,
        item_id: UUID,
        user: UserRead,
    ) -> AgendaItemRead:
        await self._managed_event(event_id, user)
        item = await self._managed_item(event_id, item_id)
        return self._to_agenda_item(item)

    async def create_agenda_item(
        self,
        event_id: UUID,
        payload: AgendaItemCreate,
        user: UserRead,
    ) -> AgendaItemRead:
        event = await self._managed_event(event_id, user, editable=True)
        session_payload = payload.session
        if payload.type != AgendaItemType.SESSION and session_payload is not None:
            raise Validation(
                "Only session agenda items can have session details",
                code="session_not_allowed_for_type",
            )
        track_id = session_payload.track_id if session_payload is not None else None
        room_id = session_payload.room_id if session_payload is not None else None
        await self._validate_track(event_id, track_id)
        await self._validate_room(event_id, room_id)

        item = AgendaItem(
            event_id=event_id,
            title=payload.title,
            type=payload.type,
            order=payload.order,
        )
        item.time_slot = TimeSlot(
            start_at=payload.time_slot.start_at,
            end_at=payload.time_slot.end_at,
            timezone=payload.time_slot.timezone or event.timezone,
        )
        if payload.type == AgendaItemType.SESSION:
            item.session = self._build_session(session_payload)

        await self._repository.add_item(item)
        created = await self._managed_item(event_id, item.id)
        return self._to_agenda_item(created)

    async def update_agenda_item(
        self,
        event_id: UUID,
        item_id: UUID,
        payload: AgendaItemUpdate,
        user: UserRead,
    ) -> AgendaItemRead:
        await self._managed_event(event_id, user, editable=True)
        item = await self._managed_item(event_id, item_id)

        if "title" in payload.model_fields_set:
            if payload.title is None:
                raise Validation("title cannot be null")
            item.title = payload.title
        if "order" in payload.model_fields_set:
            if payload.order is None:
                raise Validation("order cannot be null")
            item.order = payload.order
        if "time_slot" in payload.model_fields_set:
            if payload.time_slot is None:
                raise Validation("timeSlot cannot be null")
            self._apply_time_slot(item.time_slot, payload.time_slot)

        await self._session.flush()
        updated = await self._managed_item(event_id, item.id)
        return self._to_agenda_item(updated)

    @staticmethod
    def _apply_time_slot(slot: TimeSlot, payload: TimeSlotUpdate) -> None:
        start_at = slot.start_at
        if "start_at" in payload.model_fields_set:
            if payload.start_at is None:
                raise Validation("startAt cannot be null")
            start_at = payload.start_at
        end_at = slot.end_at
        if "end_at" in payload.model_fields_set:
            if payload.end_at is None:
                raise Validation("endAt cannot be null")
            end_at = payload.end_at
        if "timezone" in payload.model_fields_set:
            if payload.timezone is None:
                raise Validation("timezone cannot be null")
            timezone = payload.timezone
        else:
            timezone = slot.timezone
        if end_at <= start_at:
            raise Validation("endAt must be after startAt")
        slot.start_at = start_at
        slot.end_at = end_at
        slot.timezone = timezone

    async def delete_agenda_item(
        self,
        event_id: UUID,
        item_id: UUID,
        user: UserRead,
    ) -> None:
        await self._managed_event(event_id, user, editable=True)
        item = await self._managed_item(event_id, item_id)
        await self._repository.delete_item(item)
        await self._session.flush()

    async def update_session(
        self,
        session_id: UUID,
        payload: SessionUpdate,
        user: UserRead,
    ) -> AgendaItemRead:
        session = await self._managed_session(session_id, user)
        event_id = session.agenda_item.event_id
        await self._managed_event(event_id, user, editable=True)

        data = payload.model_dump(exclude_unset=True)
        for field in NON_NULL_SESSION_FIELDS:
            if field in data and data[field] is None:
                raise Validation(f"{field} cannot be null")
        await self._validate_track(event_id, data.get("track_id"))
        await self._validate_room(event_id, data.get("room_id"))

        for field, value in data.items():
            setattr(session, field, value)
        await self._session.flush()
        item = await self._managed_item(event_id, session_id)
        return self._to_agenda_item(item)

    async def list_session_speakers(
        self,
        session_id: UUID,
        user: UserRead,
    ) -> list[SpeakerAssignment]:
        session = await self._managed_session(session_id, user)
        await self._managed_event(session.agenda_item.event_id, user)
        return self._to_assignments(session)

    async def attach_speaker(
        self,
        session_id: UUID,
        speaker_id: UUID,
        role: SpeakerRole,
        user: UserRead,
    ) -> tuple[SpeakerAssignment, bool]:
        session = await self._managed_session(session_id, user)
        await self._managed_event(session.agenda_item.event_id, user, editable=True)
        speaker = await self._repository.get_speaker(speaker_id)
        if speaker is None:
            raise NotFound("Speaker not found", code="speaker_not_found")

        link = await self._repository.get_session_speaker(session_id, speaker_id)
        created = link is None
        if link is None:
            link = SessionSpeaker(session_id=session_id, speaker_id=speaker_id, role=role)
            await self._repository.add_session_speaker(link)
        else:
            link.role = role
        await self._session.flush()
        return (
            SpeakerAssignment(
                speaker=SpeakerRead.model_validate(speaker),
                role=role,
            ),
            created,
        )

    async def create_and_attach_speaker(
        self,
        session_id: UUID,
        payload: SpeakerAssignmentCreate,
        user: UserRead,
    ) -> tuple[SpeakerAssignment, bool]:
        session = await self._managed_session(session_id, user)
        await self._managed_event(session.agenda_item.event_id, user, editable=True)
        speaker = await self._repository.get_or_create_speaker(
            payload.name,
            str(payload.email).casefold(),
        )
        link = await self._repository.get_session_speaker(session_id, speaker.id)
        created = link is None
        if link is None:
            link = SessionSpeaker(
                session_id=session_id,
                speaker_id=speaker.id,
                role=payload.role,
            )
            await self._repository.add_session_speaker(link)
        else:
            link.role = payload.role
        await self._session.flush()
        return (
            SpeakerAssignment(
                speaker=SpeakerRead.model_validate(speaker),
                role=payload.role,
            ),
            created,
        )

    async def detach_speaker(
        self,
        session_id: UUID,
        speaker_id: UUID,
        user: UserRead,
    ) -> None:
        session = await self._managed_session(session_id, user)
        await self._managed_event(session.agenda_item.event_id, user, editable=True)
        link = await self._repository.get_session_speaker(session_id, speaker_id)
        if link is None:
            return
        await self._repository.delete_session_speaker(link)
        await self._session.flush()

    async def list_speakers(
        self,
        *,
        limit: int,
        offset: int,
        user: UserRead,
    ) -> SpeakerList:
        self._organizers.require_active(user)
        speakers, total = await self._repository.list_speakers(limit=limit, offset=offset)
        return SpeakerList(
            items=[SpeakerRead.model_validate(speaker) for speaker in speakers],
            total=total,
            limit=limit,
            offset=offset,
        )

    async def create_speaker(
        self,
        payload: SpeakerCreate,
        user: UserRead,
    ) -> SpeakerRead:
        await self._organizers.require_any_manage_role(user)
        speaker = Speaker(**payload.model_dump())
        await self._repository.add_speaker(speaker)
        return SpeakerRead.model_validate(speaker)

    async def get_speaker(self, speaker_id: UUID, user: UserRead) -> SpeakerRead:
        self._organizers.require_active(user)
        speaker = await self._repository.get_speaker(speaker_id)
        if speaker is None:
            raise NotFound("Speaker not found", code="speaker_not_found")
        return SpeakerRead.model_validate(speaker)

    async def update_speaker(
        self,
        speaker_id: UUID,
        payload: SpeakerUpdate,
        user: UserRead,
    ) -> SpeakerRead:
        await self._organizers.require_any_manage_role(user)
        speaker = await self._repository.get_speaker(speaker_id)
        if speaker is None:
            raise NotFound("Speaker not found", code="speaker_not_found")

        for field, value in payload.model_dump(exclude_unset=True).items():
            setattr(speaker, field, value)
        await self._session.flush()
        return await self.get_speaker(speaker_id, user)

    async def delete_speaker(self, speaker_id: UUID, user: UserRead) -> None:
        await self._organizers.require_any_manage_role(user)
        speaker = await self._repository.get_speaker(speaker_id)
        if speaker is None:
            raise NotFound("Speaker not found", code="speaker_not_found")
        await self._repository.delete_speaker(speaker)
        await self._session.flush()

    async def list_items_by_ids(
        self,
        item_ids: Sequence[UUID],
    ) -> list[AgendaItemRead]:
        """Load agenda items across events for the personal calendar sync."""
        items = await self._repository.list_agenda_items_by_ids(item_ids)
        return [self._to_agenda_item(item) for item in items]
