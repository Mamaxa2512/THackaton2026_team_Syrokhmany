"""Test bootstrap and fixtures.

Tests run against a real PostgreSQL database (see `TEST_DATABASE_URL`).
Every test runs inside an outer transaction that is rolled back, so the
database stays clean and tests never depend on execution order.

The development database is never touched: `DATABASE_URL` is overwritten
with `TEST_DATABASE_URL` before the application is imported.
"""

import asyncio
import os
import subprocess
import sys
from collections.abc import AsyncIterator, Callable, Iterator
from contextlib import asynccontextmanager
from pathlib import Path

import asyncpg
import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.pool import NullPool

DEFAULT_TEST_DATABASE_URL = "postgresql+asyncpg://eventsys:eventsys@localhost:5433/eventsys_test"

os.environ.setdefault("TEST_DATABASE_URL", DEFAULT_TEST_DATABASE_URL)
TEST_DATABASE_URL = os.environ["TEST_DATABASE_URL"]
os.environ["DATABASE_URL"] = TEST_DATABASE_URL
os.environ.setdefault("SESSION_SECRET", "test-only-secret")
os.environ.setdefault(
    "CALENDAR_TOKEN_ENCRYPTION_KEY",
    "eSRpcbLQXWfvVQJwW9UCv-aM6Q0DJh91KVjcivqdwzI=",
)

from app.calendars.providers import CalendarProviders  # noqa: E402
from app.core.clock import Clock, SystemClock  # noqa: E402
from app.db.session import get_engine, get_session  # noqa: E402
from app.main import create_app  # noqa: E402
from tests.support import FakeEmailSender, FakeWebPushSender, HarnessBase  # noqa: E402

BACKEND_ROOT = Path(__file__).resolve().parents[1]

_parsed_url = make_url(TEST_DATABASE_URL)
if not (_parsed_url.database or "").endswith("_test"):
    pytest.exit(
        "TEST_DATABASE_URL must point to a database ending with '_test', "
        f"got {_parsed_url.database!r}",
        returncode=1,
    )


async def _create_database_if_missing() -> None:
    connection = await asyncpg.connect(
        user=_parsed_url.username,
        password=_parsed_url.password,
        host=_parsed_url.host,
        port=_parsed_url.port or 5432,
        database="postgres",
    )
    try:
        exists = await connection.fetchval(
            "SELECT 1 FROM pg_database WHERE datname = $1",
            _parsed_url.database,
        )
        if not exists:
            await connection.execute(f'CREATE DATABASE "{_parsed_url.database}"')
    finally:
        await connection.close()


def _apply_app_schema() -> None:
    """Apply the application schema once per test session."""
    subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=BACKEND_ROOT,
        env={
            **os.environ,
            "DATABASE_URL": TEST_DATABASE_URL,
            "TEST_DATABASE_URL": TEST_DATABASE_URL,
        },
        check=True,
    )


async def _create_harness_table() -> None:
    engine = create_async_engine(TEST_DATABASE_URL, poolclass=NullPool)
    async with engine.begin() as connection:
        await connection.run_sync(HarnessBase.metadata.drop_all)
        await connection.run_sync(HarnessBase.metadata.create_all)
    await engine.dispose()


async def _drop_harness_table() -> None:
    engine = create_async_engine(TEST_DATABASE_URL, poolclass=NullPool)
    async with engine.begin() as connection:
        await connection.run_sync(HarnessBase.metadata.drop_all)
    await engine.dispose()


@pytest.fixture(scope="session", autouse=True)
def test_database() -> None:
    asyncio.run(_create_database_if_missing())
    _apply_app_schema()


@pytest.fixture(scope="session", autouse=True)
def harness_schema(test_database: None) -> Iterator[None]:
    asyncio.run(_create_harness_table())
    yield
    asyncio.run(_drop_harness_table())


@pytest_asyncio.fixture
async def db_session() -> AsyncIterator[AsyncSession]:
    """Session bound to an outer transaction that is rolled back after the test."""
    engine = create_async_engine(TEST_DATABASE_URL, poolclass=NullPool)
    async with engine.connect() as connection:
        transaction = await connection.begin()
        session = AsyncSession(
            bind=connection,
            expire_on_commit=False,
            join_transaction_mode="create_savepoint",
        )
        try:
            yield session
        finally:
            await session.close()
            if transaction.is_active:
                await transaction.rollback()
    await engine.dispose()


@pytest.fixture
def clock() -> Clock:
    return SystemClock()


@pytest.fixture
def email_sender() -> FakeEmailSender:
    return FakeEmailSender()


@pytest.fixture
def web_push_sender() -> FakeWebPushSender:
    return FakeWebPushSender()


@pytest.fixture
def calendar_providers() -> CalendarProviders | None:
    """Tests that exercise calendar endpoints override this with fakes."""
    return None


SessionOverride = Callable[[], AsyncIterator[AsyncSession]]


@asynccontextmanager
async def _http_client(
    *,
    clock: Clock,
    email_sender: FakeEmailSender,
    web_push_sender: FakeWebPushSender,
    calendar_providers: CalendarProviders | None,
    override_get_session: SessionOverride,
) -> AsyncIterator[AsyncClient]:
    """Build the app and an HTTP client around a session dependency override."""
    app = create_app(
        clock=clock,
        email_sender=email_sender,
        web_push_sender=web_push_sender,
        calendar_providers=calendar_providers,
    )
    app.dependency_overrides[get_session] = override_get_session

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as http_client:
        yield http_client

    app.dependency_overrides.clear()
    await get_engine().dispose()
    get_engine.cache_clear()


@pytest_asyncio.fixture
async def client(
    db_session: AsyncSession,
    clock: Clock,
    email_sender: FakeEmailSender,
    web_push_sender: FakeWebPushSender,
    calendar_providers: CalendarProviders | None,
) -> AsyncIterator[AsyncClient]:
    """HTTP client that uses the test session inside the application."""

    async def override_get_session() -> AsyncIterator[AsyncSession]:
        yield db_session

    async with _http_client(
        clock=clock,
        email_sender=email_sender,
        web_push_sender=web_push_sender,
        calendar_providers=calendar_providers,
        override_get_session=override_get_session,
    ) as http_client:
        yield http_client


@pytest_asyncio.fixture
async def transactional_client(
    db_session: AsyncSession,
    clock: Clock,
    email_sender: FakeEmailSender,
    web_push_sender: FakeWebPushSender,
    calendar_providers: CalendarProviders | None,
) -> AsyncIterator[AsyncClient]:
    """Client whose requests commit or roll back inside the test transaction.

    Each request runs in a savepoint, so returning from a use case commits its
    writes while an exception rolls them back, like the real session
    dependency. The outer test transaction still disappears after the test.
    """

    async def override_get_session() -> AsyncIterator[AsyncSession]:
        async with db_session.begin_nested():
            yield db_session

    async with _http_client(
        clock=clock,
        email_sender=email_sender,
        web_push_sender=web_push_sender,
        calendar_providers=calendar_providers,
        override_get_session=override_get_session,
    ) as http_client:
        yield http_client
