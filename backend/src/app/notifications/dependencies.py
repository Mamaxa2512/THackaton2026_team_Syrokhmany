"""Service providers for the `notifications` domain."""

from typing import Annotated

from fastapi import Depends

from app.core.dependencies import SessionDep
from app.notifications.announcements import AnnouncementService
from app.notifications.digest import DigestService
from app.notifications.registration import RegistrationNotificationService


def get_registration_notification_service(
    session: SessionDep,
) -> RegistrationNotificationService:
    return RegistrationNotificationService(session)


def get_digest_service(session: SessionDep) -> DigestService:
    return DigestService(session)


def get_announcement_service(session: SessionDep) -> AnnouncementService:
    return AnnouncementService(session)


RegistrationNotificationServiceDep = Annotated[
    RegistrationNotificationService,
    Depends(get_registration_notification_service),
]
DigestServiceDep = Annotated[DigestService, Depends(get_digest_service)]
AnnouncementServiceDep = Annotated[AnnouncementService, Depends(get_announcement_service)]
