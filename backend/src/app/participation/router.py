"""HTTP endpoints for registration cancellation and the personal plan."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, Response

from app.auth.dependencies import CurrentUserDep
from app.core.dependencies import ClockDep, SettingsDep
from app.participation.dependencies import ParticipationServiceDep
from app.participation.schemas import (
    AgendaPlanRead,
    AgendaSelectionRead,
    EventExpectationRead,
    EventExpectationWrite,
    EventFeedbackList,
    EventFeedbackRead,
    EventFeedbackSummary,
    EventFeedbackWrite,
    EventQuestionAnswerWrite,
    EventQuestionList,
    EventQuestionManagerList,
    EventQuestionManagerRead,
    EventQuestionRead,
    EventQuestionWrite,
    MyRegistrationList,
    RegistrationAttendeeList,
    RegistrationCheckInRequest,
    RegistrationCheckInResult,
)

registration_router = APIRouter()
plan_router = APIRouter()
feedback_router = APIRouter(tags=["feedback"])
questions_router = APIRouter(tags=["event questions"])
expectations_router = APIRouter(tags=["event expectations"])
Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0)]


@questions_router.post(
    "/{event_id}/questions",
    response_model=EventQuestionRead,
    status_code=201,
    summary="Submit a private question to event organizers",
)
async def create_event_question(
    event_id: UUID,
    payload: EventQuestionWrite,
    response: Response,
    participation_service: ParticipationServiceDep,
    user: CurrentUserDep,
    clock: ClockDep,
) -> EventQuestionRead:
    question = await participation_service.create_event_question(
        event_id,
        user,
        payload,
        clock.now(),
    )
    response.headers["Location"] = f"/api/v1/events/{event_id}/questions/{question.id}"
    return question


@questions_router.get(
    "/{event_id}/questions/me",
    response_model=EventQuestionList,
    summary="List the current attendee's private event questions",
)
async def list_my_event_questions(
    event_id: UUID,
    participation_service: ParticipationServiceDep,
    user: CurrentUserDep,
    limit: Limit = 20,
    offset: Offset = 0,
) -> EventQuestionList:
    return await participation_service.list_my_event_questions(
        event_id,
        user,
        limit=limit,
        offset=offset,
    )


@questions_router.get(
    "/{event_id}/questions",
    response_model=EventQuestionManagerList,
    summary="List private questions for event organizers",
)
async def list_event_questions_for_manager(
    event_id: UUID,
    participation_service: ParticipationServiceDep,
    user: CurrentUserDep,
    limit: Limit = 20,
    offset: Offset = 0,
) -> EventQuestionManagerList:
    return await participation_service.list_event_questions_for_manager(
        event_id,
        user,
        limit=limit,
        offset=offset,
    )


@questions_router.patch(
    "/{event_id}/questions/{question_id}",
    response_model=EventQuestionManagerRead,
    summary="Answer a private attendee question",
)
async def answer_event_question(
    event_id: UUID,
    question_id: UUID,
    payload: EventQuestionAnswerWrite,
    participation_service: ParticipationServiceDep,
    user: CurrentUserDep,
    clock: ClockDep,
) -> EventQuestionManagerRead:
    return await participation_service.answer_event_question(
        event_id,
        question_id,
        user,
        payload,
        clock.now(),
    )


@expectations_router.get(
    "/{event_id}/expectations/me",
    response_model=EventExpectationRead,
    summary="Get the current attendee's private event expectation",
)
async def get_my_event_expectation(
    event_id: UUID,
    participation_service: ParticipationServiceDep,
    user: CurrentUserDep,
) -> EventExpectationRead:
    return await participation_service.get_my_event_expectation(event_id, user)


@expectations_router.put(
    "/{event_id}/expectations/me",
    response_model=EventExpectationRead,
    status_code=201,
    responses={200: {"model": EventExpectationRead, "description": "Expectation updated"}},
    summary="Create or update the current attendee's private event expectation",
)
async def set_my_event_expectation(
    event_id: UUID,
    payload: EventExpectationWrite,
    response: Response,
    participation_service: ParticipationServiceDep,
    user: CurrentUserDep,
    clock: ClockDep,
) -> EventExpectationRead:
    result = await participation_service.set_my_event_expectation(
        event_id,
        user,
        payload,
        clock.now(),
    )
    response.status_code = 201 if result.created else 200
    if result.created:
        response.headers["Location"] = f"/api/v1/events/{event_id}/expectations/me"
    return result.expectation


@feedback_router.put(
    "/{event_id}/feedback/me",
    response_model=EventFeedbackRead,
    summary="Submit or update the current attendee's feedback",
)
async def submit_event_feedback(
    event_id: UUID,
    payload: EventFeedbackWrite,
    participation_service: ParticipationServiceDep,
    user: CurrentUserDep,
    clock: ClockDep,
) -> EventFeedbackRead:
    return await participation_service.submit_event_feedback(
        event_id,
        user,
        payload,
        clock.now(),
    )


@feedback_router.get(
    "/{event_id}/feedback/me",
    response_model=EventFeedbackRead,
    summary="Get the current attendee's feedback",
)
async def get_my_event_feedback(
    event_id: UUID,
    participation_service: ParticipationServiceDep,
    user: CurrentUserDep,
) -> EventFeedbackRead:
    return await participation_service.get_my_event_feedback(event_id, user)


@feedback_router.get(
    "/{event_id}/feedback/summary",
    response_model=EventFeedbackSummary,
    summary="Get public event and organizer rating aggregates",
)
async def get_event_feedback_summary(
    event_id: UUID,
    participation_service: ParticipationServiceDep,
) -> EventFeedbackSummary:
    return await participation_service.get_event_feedback_summary(event_id)


@feedback_router.get(
    "/{event_id}/feedback",
    response_model=EventFeedbackList,
    summary="List private feedback for event organizers",
)
async def list_event_feedback(
    event_id: UUID,
    participation_service: ParticipationServiceDep,
    user: CurrentUserDep,
    limit: Limit = 20,
    offset: Offset = 0,
) -> EventFeedbackList:
    return await participation_service.list_event_feedback(
        event_id,
        user,
        limit=limit,
        offset=offset,
    )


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
    user: CurrentUserDep,
    limit: Limit = 20,
    offset: Offset = 0,
) -> RegistrationAttendeeList:
    """Return event attendees to an organizer member or assigned event staff."""
    return await participation_service.list_event_attendees(
        event_id,
        user,
        limit=limit,
        offset=offset,
    )


@registration_router.post(
    "/{event_id}/check-in",
    response_model=RegistrationCheckInResult,
    summary="Check in an attendee by registration ID or pass code",
)
async def check_in_attendee(
    event_id: UUID,
    payload: RegistrationCheckInRequest,
    participation_service: ParticipationServiceDep,
    user: CurrentUserDep,
    clock: ClockDep,
) -> RegistrationCheckInResult:
    return await participation_service.check_in_attendee(
        event_id,
        payload,
        user,
        clock.now(),
    )


@registration_router.delete(
    "/{event_id}/registrations/{registration_id}/check-in",
    status_code=204,
    summary="Undo an attendee check-in",
)
async def undo_attendee_check_in(
    event_id: UUID,
    registration_id: UUID,
    participation_service: ParticipationServiceDep,
    user: CurrentUserDep,
) -> Response:
    await participation_service.undo_attendee_check_in(
        event_id,
        registration_id,
        user,
    )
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
