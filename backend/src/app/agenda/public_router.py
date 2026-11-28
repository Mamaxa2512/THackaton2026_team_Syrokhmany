"""Public event page endpoint.

The page is a read model that combines the event catalog (a lower domain)
with the program (this domain), so it lives here to keep the dependency
direction one-way.
"""

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.agenda import service
from app.agenda.schemas import PublicEventDetail
from app.db.session import get_session

router = APIRouter()


@router.get(
    "/{slug}",
    response_model=PublicEventDetail,
    summary="Get a public event with agenda and perks",
)
async def get_event(
    slug: str,
    session: Annotated[AsyncSession, Depends(get_session)],
) -> PublicEventDetail:
    """Return a published event by slug.

    `UNLISTED` events are reachable here. Draft, cancelled and private events
    are reported as not found.
    """
    return await service.get_public_event_detail(session, slug)
