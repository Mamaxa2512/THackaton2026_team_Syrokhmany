"""Process-level smoke test for the calendar worker CLI.

The worker runs as a standalone `python -m app.calendars` process from cron,
outside the API (`app.main`) and outside Alembic. Nothing else imports the
domain models there, so a missing model import surfaces as a mapper
configuration error before any work is done.
"""

import os
import subprocess
import sys
from pathlib import Path

BACKEND_SRC = Path(__file__).resolve().parents[2]


def test_reconcile_starts_and_prints_summary() -> None:
    result = subprocess.run(
        [sys.executable, "-m", "app.calendars", "--reconcile"],
        cwd=BACKEND_SRC,
        env=os.environ.copy(),
        capture_output=True,
        text=True,
        timeout=60,
    )

    assert result.returncode == 0, result.stderr
    assert "calendar sync:" in result.stdout
