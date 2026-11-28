from datetime import UTC, datetime

import pytest

from app.calendars.enums import CalendarProviderName
from app.calendars.providers import CalendarProviders
from app.core.config import Settings, get_settings
from tests.calendars.fakes import FakeCalendarProvider
from tests.support import FrozenClock


@pytest.fixture
def clock() -> FrozenClock:
    return FrozenClock(datetime(2026, 1, 1, 12, 0, tzinfo=UTC))


@pytest.fixture
def settings() -> Settings:
    return get_settings()


@pytest.fixture
def google() -> FakeCalendarProvider:
    return FakeCalendarProvider(CalendarProviderName.GOOGLE)


@pytest.fixture
def microsoft() -> FakeCalendarProvider:
    return FakeCalendarProvider(CalendarProviderName.MICROSOFT)


@pytest.fixture
def calendar_providers(
    google: FakeCalendarProvider,
    microsoft: FakeCalendarProvider,
) -> CalendarProviders:
    return CalendarProviders(
        {
            CalendarProviderName.GOOGLE: google,
            CalendarProviderName.MICROSOFT: microsoft,
        }
    )
