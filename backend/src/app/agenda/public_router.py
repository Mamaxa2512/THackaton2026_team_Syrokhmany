"""Public event page endpoint.

The page is a read model that combines the event catalog (a lower domain)
with the program (this domain), so it lives here to keep the dependency
direction one-way.
"""

from fastapi import APIRouter

from app.agenda.dependencies import AgendaServiceDep
from app.agenda.schemas import PublicEventDetail

router = APIRouter()


@router.get(
    "/{slug}",
    response_model=PublicEventDetail,
    summary="Get a public event with agenda and perks",
)
async def get_event(
    slug: str,
    agenda_service: AgendaServiceDep,
) -> PublicEventDetail:
    """Return a published event by slug.

    `UNLISTED` events are reachable here. Draft, cancelled and private events
    are reported as not found.
    """
    return await agenda_service.get_public_event_detail(slug)
