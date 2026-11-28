"""Process-level smoke test for the notifications digest CLI.

The digest job runs as a standalone `python -m app.notifications` process from
cron, outside the API (`app.main`) and outside Alembic. Nothing else imports
the domain models there, so a missing model import surfaces as a mapper
configuration error before any work is done. Configuring the mappers proves
that the registry is loaded without running the digest, sending email, or
touching the database.
"""

import os
import subprocess
import sys
from pathlib import Path

BACKEND_SRC = Path(__file__).resolve().parents[2]


def test_mappers_configure_when_cli_is_imported() -> None:
    code = (
        "import app.notifications.__main__; "
        "from sqlalchemy.orm import configure_mappers; "
        "configure_mappers(); print('ok')"
    )
    result = subprocess.run(
        [sys.executable, "-c", code],
        cwd=BACKEND_SRC,
        env=os.environ.copy(),
        capture_output=True,
        text=True,
        timeout=60,
    )

    assert result.returncode == 0, result.stderr
    assert "ok" in result.stdout
