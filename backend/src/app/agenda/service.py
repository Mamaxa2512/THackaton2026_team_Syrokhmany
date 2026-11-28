"""Use cases for the public event program."""

from collections.abc import Sequence
from datetime import datetime
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.agenda.models import AgendaItem
from app.agenda.repository import AgendaRepository
from app.agenda.schemas import (
    AgendaItemRead,
    PublicEventDetail,
    RoomRead,
    SpeakerAssignment,
    SpeakerRead,
    TimeSlotRead,
    TrackRead,
)
from app.events.service import EventService


class AgendaService:
    def __init__(self, session: AsyncSession) -> None:
        self._repository = AgendaRepository(session)
        self._events = EventService(session)

    @staticmethod
    def _to_agenda_item(item: AgendaItem) -> AgendaItemRead:
        session = item.session
        return AgendaItemRead(
            id=item.id,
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
            speakers=(
                [
                    SpeakerAssignment(
                        speaker=SpeakerRead.model_validate(link.speaker),
                        role=link.role,
                    )
                    for link in sorted(
                        session.speaker_links,
                        key=lambda link: (link.speaker.name, link.role.value),
                    )
                ]
                if session is not None
                else []
            ),
        )

    async def get_public_event_detail(self, slug: str) -> PublicEventDetail:
        event = await self._events.get_public_event(slug)
        agenda_items = await self._repository.list_public_agenda(event.id)
        return PublicEventDetail(
            **event.model_dump(),
            agenda=[self._to_agenda_item(item) for item in agenda_items],
        )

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

    async def list_items_by_ids(
        self,
        item_ids: Sequence[UUID],
    ) -> list[AgendaItemRead]:
        """Load agenda items across events for the personal calendar sync."""
        items = await self._repository.list_agenda_items_by_ids(item_ids)
        return [self._to_agenda_item(item) for item in items]
