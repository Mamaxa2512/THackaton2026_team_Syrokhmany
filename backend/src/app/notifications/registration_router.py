"""HTTP endpoint for the cross-domain registration + confirmation use case.

The route lives in the topmost domain so lower domains never import
notifications; the URL still models the participation resource.
"""

from uuid import UUID

from fastapi import APIRouter, Response

from app.auth.dependencies import CurrentUserDep
from app.core.dependencies import EmailSenderDep, SettingsDep
from app.notifications.dependencies import RegistrationNotificationServiceDep
from app.participation.schemas import RegistrationRead

router = APIRouter()


@router.put(
    "/{event_id}/registrations/me",
    response_model=RegistrationRead,
    status_code=201,
    summary="Register the current user for an event",
)
async def register_for_event(
    event_id: UUID,
    response: Response,
    registration_service: RegistrationNotificationServiceDep,
    user: CurrentUserDep,
    sender: EmailSenderDep,
    settings: SettingsDep,
) -> RegistrationRead:
    """Create a registration, or return the existing one.

    The confirmation email is sent immediately only when this call created
    the registration (or reactivated a cancelled one).
    """
    result = await registration_service.register_and_confirm(
        user=user,
        event_id=event_id,
        sender=sender,
        app_url=settings.app_url,
    )
    response.status_code = 201 if result.created else 200
    if result.created:
        response.headers["Location"] = f"/api/v1/events/{event_id}/registrations/me"
    return result.registration
