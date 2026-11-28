"""Calendar sync worker.

Run it from cron for the periodic reconcile, for example every 15 minutes:

    cd backend/src && uv run python -m app.calendars --reconcile

`--reconcile` queues every active connection that is due; the worker then
processes all due jobs, one transaction each.
"""

import argparse
import asyncio

# Standalone runner: neither `app.main` (API) nor Alembic imported the models
# here, so register every model to resolve the string-based relationships.
import app.db.models  # noqa: F401
from app.calendars.providers import build_calendar_providers
from app.calendars.sync import CalendarSyncService
from app.core.clock import SystemClock
from app.core.config import get_settings
from app.db.session import get_sessionmaker


async def _run(*, reconcile: bool, interval_minutes: int) -> tuple[int, int]:
    settings = get_settings()
    providers = build_calendar_providers(settings)
    clock = SystemClock()
    sessionmaker = get_sessionmaker()

    queued = 0
    if reconcile:
        async with sessionmaker() as session:
            async with session.begin():
                queued = await CalendarSyncService(session).enqueue_due(
                    now=clock.now(),
                    interval_minutes=interval_minutes,
                )

    processed = 0
    while True:
        async with sessionmaker() as session:
            async with session.begin():
                handled = await CalendarSyncService(session).process_next(
                    providers=providers,
                    clock=clock,
                    settings=settings,
                )
        if not handled:
            return queued, processed
        processed += 1


def main() -> None:
    parser = argparse.ArgumentParser(description="Reconcile personal plans with calendars.")
    parser.add_argument(
        "--reconcile",
        action="store_true",
        help="Queue due connections before processing jobs.",
    )
    parser.add_argument(
        "--interval",
        type=int,
        default=None,
        help="Minutes between periodic reconciles (defaults to settings).",
    )
    args = parser.parse_args()

    settings = get_settings()
    interval = args.interval or settings.calendar_reconcile_interval_minutes
    queued, processed = asyncio.run(_run(reconcile=args.reconcile, interval_minutes=interval))
    print(f"calendar sync: queued={queued} processed={processed}")


if __name__ == "__main__":
    main()
