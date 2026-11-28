"""HTTP endpoints for the venue reference catalog."""

from typing import Annotated

from fastapi import APIRouter, Query, Response

from app.auth.dependencies import CurrentUserDep
from app.events.dependencies import VenueServiceDep
from app.events.schemas import VenueCreate, VenueList, VenueRead

router = APIRouter(tags=["venues"])
Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0)]


@router.get("/venues")
async def list_venues(
    venue_service: VenueServiceDep,
    user: CurrentUserDep,
    limit: Limit = 20,
    offset: Offset = 0,
) -> VenueList:
    return await venue_service.list_venues(limit=limit, offset=offset)


@router.post("/venues", status_code=201)
async def create_venue(
    payload: VenueCreate,
    response: Response,
    venue_service: VenueServiceDep,
    user: CurrentUserDep,
) -> VenueRead:
    result = await venue_service.create_venue(payload, user)
    response.headers["Location"] = f"/api/v1/venues/{result.id}"
    return result
