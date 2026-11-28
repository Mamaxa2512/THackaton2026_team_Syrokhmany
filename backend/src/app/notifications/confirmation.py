"""Transactional email senders used by other domains' use cases."""

from app.core.email import EmailAttachment, EmailMessage, EmailSender
from app.events.calendar import build_event_calendar
from app.events.schemas import EventSummary
from app.notifications.templates import EmailRecipient, render_registration_confirmation


async def send_registration_confirmation(
    *,
    recipient: EmailRecipient,
    event: EventSummary,
    sender: EmailSender,
    app_url: str,
) -> None:
    """Send the confirmation immediately, with the event calendar attached."""
    content = render_registration_confirmation(recipient, event, app_url=app_url)
    calendar = build_event_calendar(event, app_url=app_url)
    await sender.send(
        EmailMessage(
            to=recipient.email,
            subject=content.subject,
            text=content.text_body,
            html=content.html_body,
            attachments=(
                EmailAttachment(
                    filename=f"event-{event.slug}.ics",
                    content=calendar,
                    mime_type="text/calendar",
                ),
            ),
        )
    )
