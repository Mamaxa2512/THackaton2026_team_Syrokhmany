"""HTTP endpoints for registration cancellation and the personal plan calendar."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, Response

from app.auth.dependencies import CurrentUserDep
from app.core.dependencies import SettingsDep
from app.participation.dependencies import ParticipationServiceDep

registration_router = APIRouter()
plan_router = APIRouter()


@registration_router.delete(
    "/{event_id}/registrations/me",
    status_code=204,
    summary="Cancel the current user's registration",
)
async def cancel_registration(
    event_id: UUID,
    participation_service: ParticipationServiceDep,
    user: CurrentUserDep,
) -> Response:
    await participation_service.cancel_registration(user_id=user.id, event_id=event_id)
    return Response(status_code=204)


@plan_router.get(
    "/agenda-selections/calendar.ics",
    summary="Download the personal plan as an .ics calendar",
    response_class=Response,
)
async def download_plan_calendar(
    event_id: Annotated[UUID, Query(alias="eventId")],
    participation_service: ParticipationServiceDep,
    user: CurrentUserDep,
    settings: SettingsDep,
) -> Response:
    """Return one VEVENT per selected slot for the given event."""
    event, content = await participation_service.build_plan_calendar(
        user_id=user.id,
        event_id=event_id,
        app_url=settings.app_url,
    )
    return Response(
        content=content,
        media_type="text/calendar; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="plan-{event.slug}.ics"',
        },
    )
