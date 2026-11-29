"""HTTP endpoints for registration cancellation, attendance and the plan."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, Response

from app.auth.dependencies import CurrentUserDep
from app.core.dependencies import ClockDep, SettingsDep
from app.events.dependencies import EventAccessDep
from app.participation.dependencies import ParticipationServiceDep
from app.participation.schemas import (
    AgendaPlanRead,
    AgendaSelectionRead,
    CheckInRead,
    CheckInRequest,
    EventFeedbackRead,
    FeedbackSubmit,
    MyRegistrationList,
    RegistrationAttendeeList,
)

registration_router = APIRouter()
plan_router = APIRouter()
Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0)]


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
    "/registrations",
    response_model=MyRegistrationList,
    summary="List the current user's registrations",
)
async def my_registrations(
    participation_service: ParticipationServiceDep,
    user: CurrentUserDep,
    limit: Limit = 20,
    offset: Offset = 0,
) -> MyRegistrationList:
    """Return every registration of the current user, newest first."""
    return await participation_service.list_my_registrations(
        user.id,
        limit=limit,
        offset=offset,
    )


@registration_router.get(
    "/{event_id}/registrations",
    response_model=RegistrationAttendeeList,
    summary="List the attendees of one event",
)
async def list_event_attendees(
    event_id: UUID,
    participation_service: ParticipationServiceDep,
    access: EventAccessDep,
    limit: Limit = 20,
    offset: Offset = 0,
) -> RegistrationAttendeeList:
    """Return the attendees of a single event; only its team and staff may call this."""
    return await participation_service.list_event_attendees(
        event_id,
        limit=limit,
        offset=offset,
    )


@registration_router.post(
    "/{event_id}/check-in",
    response_model=CheckInRead,
    tags=["attendance"],
    summary="Check in an attendee by pass code or registration id",
)
async def check_in(
    event_id: UUID,
    payload: CheckInRequest,
    participation_service: ParticipationServiceDep,
    access: EventAccessDep,
    clock: ClockDep,
) -> CheckInRead:
    """Check the attendee in, or report the original check-in if already done."""
    return await participation_service.check_in(event_id, payload, clock.now())


@registration_router.delete(
    "/{event_id}/registrations/{registration_id}/check-in",
    status_code=204,
    tags=["attendance"],
    summary="Undo an attendee check-in",
)
async def undo_check_in(
    event_id: UUID,
    registration_id: UUID,
    participation_service: ParticipationServiceDep,
    access: EventAccessDep,
) -> Response:
    """Clear the check-in and restore the registration to CONFIRMED."""
    await participation_service.undo_check_in(event_id, registration_id)
    return Response(status_code=204)


@registration_router.put(
    "/{event_id}/feedback/me",
    response_model=EventFeedbackRead,
    tags=["feedback"],
    summary="Submit or replace the current user's post-event feedback",
)
async def submit_feedback(
    event_id: UUID,
    payload: FeedbackSubmit,
    participation_service: ParticipationServiceDep,
    user: CurrentUserDep,
    clock: ClockDep,
) -> EventFeedbackRead:
    """Upsert the attendee's feedback once the event has ended."""
    return await participation_service.submit_feedback(
        event_id,
        user.id,
        payload,
        clock.now(),
    )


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


@plan_router.put(
    "/agenda-selections/{agenda_item_id}",
    response_model=AgendaSelectionRead,
    status_code=201,
    responses={
        200: {
            "model": AgendaSelectionRead,
            "description": "Selection already existed",
        }
    },
    summary="Add an agenda item to the personal plan",
)
async def add_agenda_selection(
    agenda_item_id: UUID,
    response: Response,
    participation_service: ParticipationServiceDep,
    user: CurrentUserDep,
) -> AgendaSelectionRead:
    """Create the selection, or return the existing one, with any clashes."""
    result = await participation_service.add_plan_item(
        user=user,
        agenda_item_id=agenda_item_id,
    )
    response.status_code = 201 if result.created else 200
    if result.created:
        response.headers["Location"] = f"/api/v1/users/me/agenda-selections/{agenda_item_id}"
    return result.selection


@plan_router.delete(
    "/agenda-selections/{agenda_item_id}",
    status_code=204,
    summary="Remove an agenda item from the personal plan",
)
async def remove_agenda_selection(
    agenda_item_id: UUID,
    participation_service: ParticipationServiceDep,
    user: CurrentUserDep,
) -> Response:
    """Remove the current user's selection; repeated calls are harmless."""
    await participation_service.remove_plan_item(
        user_id=user.id,
        agenda_item_id=agenda_item_id,
    )
    return Response(status_code=204)


@plan_router.get(
    "/agenda-selections",
    response_model=AgendaPlanRead,
    summary="Get the personal plan for an event",
)
async def get_agenda_plan(
    event_id: Annotated[UUID, Query(alias="eventId")],
    participation_service: ParticipationServiceDep,
    user: CurrentUserDep,
) -> AgendaPlanRead:
    """Return the current user's selections for one event, grouped by day."""
    return await participation_service.get_plan(user=user, event_id=event_id)
