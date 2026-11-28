"""Test bootstrap.

The full harness on a dedicated PostgreSQL database arrives in #80.
For now this only provides the settings required to import the app.
"""

import os

os.environ.setdefault(
    "DATABASE_URL",
    "postgresql+asyncpg://events:events@localhost:5432/events",
)
os.environ.setdefault("SESSION_SECRET", "test-only-secret")
