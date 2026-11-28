"""Run the plan-digest job from the command line."""

import argparse
import asyncio
from datetime import UTC, date, datetime

# Standalone runner: neither `app.main` (API) nor Alembic imported the models
# here, so register every model to resolve the string-based relationships.
import app.db.models  # noqa: F401
from app.core.config import get_settings
from app.core.email import SmtpEmailSender
from app.db.session import get_sessionmaker
from app.notifications.digest import DigestService


async def _run(day: date, now: datetime | None) -> None:
    settings = get_settings()
    sender = SmtpEmailSender(
        host=settings.smtp_host,
        port=settings.smtp_port,
        sender=settings.smtp_from,
    )
    async with get_sessionmaker()() as session:
        async with session.begin():
            result = await DigestService(session).run_digest_job(sender, day=day, now=now)
    print(
        f"digest {day.isoformat()}: scheduled={result.scheduled} "
        f"sent={result.sent} failed={result.failed} cancelled={result.cancelled}"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Send the event-day plan digest.")
    parser.add_argument("--date", type=date.fromisoformat, default=date.today())
    parser.add_argument("--now", type=datetime.fromisoformat, default=None)
    args = parser.parse_args()
    now = args.now
    if now is not None and now.tzinfo is None:
        now = now.replace(tzinfo=UTC)
    asyncio.run(_run(args.date, now))


if __name__ == "__main__":
    main()
