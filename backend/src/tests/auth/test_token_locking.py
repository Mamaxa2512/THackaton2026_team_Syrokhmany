"""A code must be consumable only once, even by concurrent requests."""

import asyncio
from uuid import uuid4

from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.pool import NullPool

from app.auth.models import AuthToken, AuthTokenPurpose
from app.auth.repository import AuthRepository
from app.core.config import get_settings
from app.users.models import User
from tests.factories import create_login_token, create_user
from tests.support import FrozenClock

TIMEOUT_SECONDS = 0.3


async def test_find_active_token_waits_for_the_row_lock(clock: FrozenClock) -> None:
    engine = create_async_engine(get_settings().database_url, poolclass=NullPool)
    now = clock.now()

    async with AsyncSession(engine, expire_on_commit=False) as setup:
        user = await create_user(setup, email=f"lock-{uuid4().hex}@example.com")
        await create_login_token(
            setup,
            user,
            code="12345678",
            secret=get_settings().session_secret,
            now=now,
        )
        await setup.commit()

    session_a = AsyncSession(engine, expire_on_commit=False)
    session_b = AsyncSession(engine, expire_on_commit=False)
    task: asyncio.Task[AuthToken | None] | None = None
    try:
        token = await AuthRepository(session_a).find_active_token(
            user_id=user.id,
            purpose=AuthTokenPurpose.LOGIN_CODE,
            now=now,
        )
        assert token is not None
        token.used_at = now
        await session_a.flush()

        task = asyncio.create_task(
            AuthRepository(session_b).find_active_token(
                user_id=user.id,
                purpose=AuthTokenPurpose.LOGIN_CODE,
                now=now,
            )
        )
        done, _ = await asyncio.wait({task}, timeout=TIMEOUT_SECONDS)
        assert not done, "the second request must wait for the row lock"

        await session_a.commit()

        assert await asyncio.wait_for(task, timeout=5) is None
        task = None
    finally:
        if task is not None and not task.done():
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
        await session_a.rollback()
        await session_b.rollback()
        await session_a.close()
        await session_b.close()
        async with AsyncSession(engine) as cleanup:
            await cleanup.execute(delete(AuthToken).where(AuthToken.user_id == user.id))
            await cleanup.execute(delete(User).where(User.id == user.id))
            await cleanup.commit()
        await engine.dispose()
