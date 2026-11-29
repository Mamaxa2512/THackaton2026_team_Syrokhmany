"""Run the plan digest and deliver due plan notifications and broadcasts."""

import argparse
import asyncio
from datetime import UTC, date, datetime

# Standalone runner: neither `app.main` (API) nor Alembic imported the models
# here, so register every model to resolve the string-based relationships.
import app.db.models  # noqa: F401
from app.core.config import get_settings
from app.core.email import SmtpEmailSender
from app.core.webpush import DisabledWebPushSender, PyWebPushSender
from app.db.session import get_sessionmaker
from app.notifications.digest import DigestService
from app.notifications.service import NotificationService
from app.notifications.updates_service import EventUpdateService


def _current(now: datetime | None) -> datetime:
    return now if now is not None else datetime.now(UTC)


async def _run(day: date, now: datetime | None) -> None:
    settings = get_settings()
    email_sender = SmtpEmailSender(
        host=settings.smtp_host,
        port=settings.smtp_port,
        sender=settings.smtp_from,
    )
    push_sender = (
        PyWebPushSender(settings) if settings.vapid_private_key else DisabledWebPushSender()
    )
    sessionmaker = get_sessionmaker()

    async with sessionmaker() as session:
        async with session.begin():
            result = await DigestService(session).run_digest_job(
                email_sender,
                day=day,
                now=_current(now),
            )
    print(
        f"digest {day.isoformat()}: scheduled={result.scheduled} "
        f"sent={result.sent} failed={result.failed} cancelled={result.cancelled}"
    )

    async with sessionmaker() as session:
        async with session.begin():
            sync = await NotificationService(session).sync_plan_notifications(
                now=_current(now),
                settings=settings,
            )
    print(
        f"plan notifications: reminders={sync.reminders} "
        f"changes={sync.changes} cancelled={sync.cancelled}"
    )

    async with sessionmaker() as session:
        delivery = await NotificationService(session).deliver_due(
            now=_current(now),
            push_sender=push_sender,
            email_sender=email_sender,
            settings=settings,
        )
    print(f"delivery: sent={delivery.sent} failed={delivery.failed} cancelled={delivery.cancelled}")

    async with sessionmaker() as session:
        broadcasts = await EventUpdateService(session).deliver_queued(
            now=_current(now),
            settings=settings,
            email_sender=email_sender,
            push_sender=push_sender,
        )
    print(
        f"broadcast delivery: sent={broadcasts.sent} "
        f"failed={broadcasts.failed} cancelled={broadcasts.cancelled}"
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Send the digest, reconcile plan notifications and deliver queued updates."
    )
    parser.add_argument("--date", type=date.fromisoformat, default=date.today())
    parser.add_argument("--now", type=datetime.fromisoformat, default=None)
    args = parser.parse_args()
    now = args.now
    if now is not None and now.tzinfo is None:
        now = now.replace(tzinfo=UTC)
    asyncio.run(_run(args.date, now))


if __name__ == "__main__":
    main()
