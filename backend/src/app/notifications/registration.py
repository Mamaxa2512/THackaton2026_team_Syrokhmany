"""Registration use case that spans participation and notifications."""

import logging
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.email import EmailSender
from app.notifications.confirmation import send_registration_confirmation
from app.notifications.templates import EmailRecipient
from app.participation import service as participation_service
from app.participation.service import RegistrationResult
from app.users.schemas import UserRead

logger = logging.getLogger(__name__)


def _recipient(user: UserRead) -> EmailRecipient:
    return EmailRecipient(
        email=user.email,
        name=user.name,
        locale=user.locale,
        timezone=user.timezone,
    )


async def register_and_confirm(
    session: AsyncSession,
    *,
    user: UserRead,
    event_id: UUID,
    sender: EmailSender,
    app_url: str,
) -> RegistrationResult:
    """Register the user and send the confirmation as part of the same use case.

    SMTP failure must not hide a successful registration; it is logged and the
    registration is returned normally.
    """
    result = await participation_service.register_for_event(
        session,
        user=user,
        event_id=event_id,
    )
    if not result.created:
        return result

    try:
        await send_registration_confirmation(
            recipient=_recipient(user),
            event=result.event,
            sender=sender,
            app_url=app_url,
        )
    except Exception:  # noqa: BLE001 - registration must not fail on SMTP
        logger.exception(
            "registration confirmation email failed",
            extra={"user_id": str(user.id), "event_id": str(event_id)},
        )
    return result
