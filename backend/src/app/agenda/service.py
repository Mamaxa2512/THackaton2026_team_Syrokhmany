"""Use cases for the public event program."""

from sqlalchemy.ext.asyncio import AsyncSession

from app.agenda import repository
from app.agenda.models import AgendaItem
from app.agenda.schemas import (
    AgendaItemRead,
    PublicEventDetail,
    RoomRead,
    SpeakerAssignment,
    SpeakerRead,
    TimeSlotRead,
    TrackRead,
)
from app.events import service as events_service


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


async def get_public_event_detail(session: AsyncSession, slug: str) -> PublicEventDetail:
    event = await events_service.get_public_event(session, slug)
    agenda_items = await repository.list_public_agenda(session, event.id)
    return PublicEventDetail(
        **event.model_dump(),
        agenda=[_to_agenda_item(item) for item in agenda_items],
    )
