from datetime import timedelta

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.users.models import UserStatus
from tests.factories import create_auth_session, create_user
from tests.support import FrozenClock
from tests.utils import assert_response

TOKEN = "test-session-token"
COOKIE = {"cookie": f"session={TOKEN}"}


async def test_returns_the_current_user(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    user = await create_user(db_session, email="attendee@example.com", timezone="Europe/Berlin")
    await create_auth_session(db_session, user, token=TOKEN)

    response = await client.get("/api/v1/users/me", headers=COOKIE)

    assert_response(response, 200)
    body = response.json()
    assert body["id"] == str(user.id)
    assert body["email"] == "attendee@example.com"
    assert body["timezone"] == "Europe/Berlin"
    assert body["globalRole"] == "USER"
    assert body["status"] == "ACTIVE"
    assert body["notificationsEnabled"] is True
    assert "emailVerifiedAt" in body
    assert "passwordHash" not in body
    assert "password_hash" not in body


async def test_without_a_cookie_returns_401(client: AsyncClient) -> None:
    response = await client.get("/api/v1/users/me")

    assert_response(response, 401)
    assert response.json()["error"]["code"] == "unauthenticated"


async def test_an_unknown_token_returns_401(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    user = await create_user(db_session)
    await create_auth_session(db_session, user, token=TOKEN)

    response = await client.get("/api/v1/users/me", headers={"cookie": "session=forged-token"})

    assert_response(response, 401)


async def test_an_expired_session_returns_401(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    user = await create_user(db_session)
    await create_auth_session(db_session, user, token=TOKEN, now=clock.now())
    clock.advance(days=31)

    response = await client.get("/api/v1/users/me", headers=COOKIE)

    assert_response(response, 401)


async def test_a_revoked_session_returns_401(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    user = await create_user(db_session)
    await create_auth_session(
        db_session,
        user,
        token=TOKEN,
        now=clock.now() - timedelta(days=1),
        revoked_at=clock.now(),
    )

    response = await client.get("/api/v1/users/me", headers=COOKIE)

    assert_response(response, 401)


async def test_a_blocked_user_returns_401(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    user = await create_user(db_session, status=UserStatus.BLOCKED)
    await create_auth_session(db_session, user, token=TOKEN)

    response = await client.get("/api/v1/users/me", headers=COOKIE)

    assert_response(response, 401)
