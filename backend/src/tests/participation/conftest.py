from datetime import UTC, datetime

import pytest

from tests.support import FrozenClock


@pytest.fixture
def clock() -> FrozenClock:
    """After the default factory event (May 1st) so post-event flows can run."""
    return FrozenClock(datetime(2026, 6, 1, 12, tzinfo=UTC))
