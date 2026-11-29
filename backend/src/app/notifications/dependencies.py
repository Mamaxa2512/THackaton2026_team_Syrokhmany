"""Service providers for the `notifications` domain."""

from typing import Annotated

from fastapi import Depends

from app.core.dependencies import SessionDep
from app.notifications.digest import DigestService
from app.notifications.registration import RegistrationNotificationService
from app.notifications.updates_service import EventUpdateService


def get_registration_notification_service(
    session: SessionDep,
) -> RegistrationNotificationService:
    return RegistrationNotificationService(session)


def get_digest_service(session: SessionDep) -> DigestService:
    return DigestService(session)


def get_event_update_service(session: SessionDep) -> EventUpdateService:
    return EventUpdateService(session)


RegistrationNotificationServiceDep = Annotated[
    RegistrationNotificationService,
    Depends(get_registration_notification_service),
]
DigestServiceDep = Annotated[DigestService, Depends(get_digest_service)]
EventUpdateServiceDep = Annotated[EventUpdateService, Depends(get_event_update_service)]
