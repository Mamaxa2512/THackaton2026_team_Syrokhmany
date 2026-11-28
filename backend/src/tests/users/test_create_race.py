"""Creating a pending user must survive a concurrent insert of the same email."""

import asyncio
from uuid import uuid4

import pytest
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_sessionmaker
from app.users.models import User
from app.users.repository import UserRepository
from app.users.service import UserService
from tests.factories import create_user

EMAIL = "race@example.com"


async def test_get_or_create_pending_recovers_from_a_duplicate_insert(
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    existing = await create_user(db_session, email=EMAIL)
    original_find = UserRepository.find_by_email
    calls = 0

    async def find_by_email(self: UserRepository, email: str) -> User | None:
        nonlocal calls
        calls += 1
        if calls == 1:
            return None
        return await original_find(self, email)

    monkeypatch.setattr(UserRepository, "find_by_email", find_by_email)

    found = await UserService(db_session).get_or_create_pending(EMAIL)

    assert found.id == existing.id
    assert calls >= 2
    count = await db_session.scalar(
        select(func.count()).select_from(User).where(User.email == EMAIL)
    )
    assert count == 1


async def test_get_or_create_pending_waits_for_an_uncommitted_concurrent_insert(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sessionmaker = get_sessionmaker()
    email = f"race-{uuid4().hex}@example.com"
    session_a = sessionmaker()
    session_b = sessionmaker()
    task: asyncio.Task[User] | None = None
    inserting = asyncio.Event()
    original_create = UserRepository.create

    async def create_after_signal(self: UserRepository, email: str) -> User:
        inserting.set()
        return await original_create(self, email)

    monkeypatch.setattr(UserRepository, "create", create_after_signal)

    try:
        user = await create_user(session_a, email=email)
        await session_a.flush()
        user_id = user.id

        task = asyncio.create_task(UserService(session_b).get_or_create_pending(email))
        await asyncio.wait_for(inserting.wait(), timeout=5)
        assert not task.done(), "the concurrent insert must block on the unique index"

        await session_a.commit()

        found = await asyncio.wait_for(task, timeout=5)
        task = None
        assert found.id == user_id

        async with sessionmaker() as check:
            count = await check.scalar(
                select(func.count()).select_from(User).where(User.email == email)
            )
            assert count == 1
    finally:
        if task is not None and not task.done():
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
        await session_a.rollback()
        await session_b.rollback()
        await session_a.close()
        await session_b.close()
        async with sessionmaker() as cleanup:
            await cleanup.execute(delete(User).where(User.email == email))
            await cleanup.commit()
