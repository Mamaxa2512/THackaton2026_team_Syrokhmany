"""Organizer broadcasts and the attendee updates feed of one event.

A broadcast persists its `EventAnnouncement` first, then fans out through the
injected transports. A failure of one recipient or channel is logged and the
rest are still delivered; the request answers 202 once fan-out was attempted.
"""

import json
import logging
from datetime import datetime
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.agenda.service import AgendaService
from app.core.config import Settings
from app.core.email import EmailMessage, EmailSender
from app.core.webpush import WebPushSender
from app.events.schemas import EventSummary
from app.events.service import EventService
from app.notifications.enums import AnnouncementAudience
from app.notifications.models import EventAnnouncement
from app.notifications.repository import NotificationRepository
from app.notifications.schemas import (
    AnnouncementCreate,
    AnnouncementRead,
    EventUpdateList,
    EventUpdateRead,
)
from app.notifications.templates import EmailRecipient, render_announcement
from app.participation.service import ParticipationService
from app.users.schemas import UserRead
from app.users.service import UserService

logger = logging.getLogger(__name__)

DEFAULT_TITLE = "Event update"
ANNOUNCEMENT_CHANNEL = "ANNOUNCEMENT"


class AnnouncementService:
    def __init__(self, session: AsyncSession) -> None:
        self._repository = NotificationRepository(session)
        self._events = EventService(session)
        self._participation = ParticipationService(session)
        self._agenda = AgendaService(session)
        self._users = UserService(session)

    @staticmethod
    def _to_update(announcement: EventAnnouncement) -> EventUpdateRead:
        return EventUpdateRead(
            id=announcement.id,
            event_id=announcement.event_id,
            channel=ANNOUNCEMENT_CHANNEL,
            title=announcement.title,
            body=announcement.body,
            sent_at=announcement.sent_at,
        )

    async def list_updates(
        self,
        event_id: UUID,
        *,
        limit: int,
        offset: int,
    ) -> EventUpdateList:
        """List the public updates of a published public event, newest first."""
        event = await self._events.get_public_event_summary(event_id)
        announcements = await self._repository.list_announcements(
            event.id,
            limit=limit,
            offset=offset,
        )
        total = await self._repository.count_announcements(event.id)
        return EventUpdateList(
            items=[self._to_update(announcement) for announcement in announcements],
            total=total,
            limit=limit,
            offset=offset,
        )

    async def broadcast(
        self,
        event_id: UUID,
        payload: AnnouncementCreate,
        actor: UserRead,
        *,
        now: datetime,
        email_sender: EmailSender,
        push_sender: WebPushSender,
        settings: Settings,
    ) -> AnnouncementRead:
        """Persist one organizer broadcast and fan it out; access is checked by the caller."""
        event = await self._events.get_event_summary(event_id)
        recipients = await self._recipients(event, payload.audience)
        title = (payload.title or "").strip() or DEFAULT_TITLE

        announcement = await self._repository.add_announcement(
            EventAnnouncement(
                event_id=event.id,
                created_by_id=actor.id,
                title=title,
                body=payload.body,
                audience=payload.audience,
                recipient_count=len(recipients),
                sent_at=now,
            )
        )

        push_payload = json.dumps(
            {
                "title": title,
                "body": payload.body,
                "url": self._event_url(settings, event),
                "tag": f"announcement:{announcement.id}",
            }
        )
        for recipient in recipients:
            if payload.send_email:
                await self._send_email(
                    recipient=recipient,
                    event=event,
                    title=title,
                    body=payload.body,
                    sender=email_sender,
                    app_url=settings.app_url,
                )
            if payload.send_web_push:
                await self._send_push(
                    user=recipient,
                    payload=push_payload,
                    sender=push_sender,
                    now=now,
                )

        return AnnouncementRead(
            id=announcement.id,
            sent_at=announcement.sent_at,
            recipient_count=announcement.recipient_count,
        )

    async def _recipients(
        self,
        event: EventSummary,
        audience: AnnouncementAudience,
    ) -> list[UserRead]:
        if audience == AnnouncementAudience.ALL_REGISTERED:
            return await self._participation.list_notifiable_attendees(event.id)

        pairs = await self._participation.list_plan_selection_pairs()
        items = await self._agenda.list_items_by_ids(
            list(dict.fromkeys(item_id for _, item_id in pairs))
        )
        event_item_ids = {item.id for item in items if item.event_id == event.id}
        candidates = list(
            dict.fromkeys(user_id for user_id, item_id in pairs if item_id in event_item_ids)
        )
        # Cancelling a registration leaves its plan rows behind. A cancelled
        # attendee must not receive plan mail; a plan without any registration
        # row keeps its audience.
        active_ids = set(await self._participation.list_active_attendee_ids(event.id))
        registered_ids = set(await self._participation.list_attendee_ids(event.id))
        ineligible_ids = registered_ids - active_ids
        user_ids = [user_id for user_id in candidates if user_id not in ineligible_ids]
        return await self._users.list_notifiable_users(user_ids)

    @staticmethod
    def _event_url(settings: Settings, event: EventSummary) -> str:
        return f"{settings.app_url.rstrip('/')}/events/{event.slug}"

    @staticmethod
    async def _send_email(
        *,
        recipient: UserRead,
        event: EventSummary,
        title: str,
        body: str,
        sender: EmailSender,
        app_url: str,
    ) -> None:
        try:
            content = render_announcement(
                EmailRecipient.from_user(recipient),
                event,
                title=title,
                body=body,
                app_url=app_url,
            )
            await sender.send(
                EmailMessage(
                    to=recipient.email,
                    subject=content.subject,
                    text=content.text_body,
                    html=content.html_body,
                )
            )
        except Exception:  # noqa: BLE001 - one recipient must not stop the broadcast
            logger.warning(
                "announcement email failed",
                extra={"user_id": str(recipient.id), "event_id": str(event.id)},
            )

    async def _send_push(
        self,
        *,
        user: UserRead,
        payload: str,
        sender: WebPushSender,
        now: datetime,
    ) -> None:
        try:
            targets = await self._users.list_active_push_targets(user.id)
        except Exception:  # noqa: BLE001 - one recipient must not stop the broadcast
            logger.warning("could not load push targets", extra={"user_id": str(user.id)})
            return

        for target in targets:
            try:
                result = await sender.send(
                    endpoint=target.endpoint,
                    p256dh=target.p256dh,
                    auth=target.auth,
                    payload=payload,
                )
            except Exception:  # noqa: BLE001 - one target must not stop the broadcast
                logger.warning(
                    "announcement push failed",
                    extra={"user_id": str(user.id), "subscription_id": str(target.id)},
                )
                continue
            if result.gone:
                await self._revoke_target(user_id=user.id, subscription_id=target.id, now=now)

    async def _revoke_target(
        self,
        *,
        user_id: UUID,
        subscription_id: UUID,
        now: datetime,
    ) -> None:
        try:
            await self._users.revoke_push_target(
                user_id=user_id,
                subscription_id=subscription_id,
                now=now,
            )
        except Exception:  # noqa: BLE001 - revocation is best effort
            logger.warning(
                "could not revoke a gone push target",
                extra={"user_id": str(user_id), "subscription_id": str(subscription_id)},
            )
