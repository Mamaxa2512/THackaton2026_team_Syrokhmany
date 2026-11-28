from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.models import AuthSession
from app.users.models import User
from tests.auth.helpers import EMAIL, sign_in
from tests.factories import create_auth_session
from tests.support import FakeEmailSender, FrozenClock
from tests.utils import assert_response

OTHER_TOKEN = "another-session-token"


async def test_logout_revokes_the_current_session(
    client: AsyncClient,
    db_session: AsyncSession,
    email_sender: FakeEmailSender,
    clock: FrozenClock,
) -> None:
    signed_in = await sign_in(client, email_sender)
    assert_response(signed_in, 201)
    token = client.cookies.get("session")
    assert token is not None

    response = await client.delete("/api/v1/auth/sessions/current")

    assert_response(response, 204)
    assert client.cookies.get("session") is None

    user = await db_session.scalar(select(User).where(User.email == EMAIL))
    assert user is not None
    stored = await db_session.scalar(select(AuthSession).where(AuthSession.user_id == user.id))
    assert stored is not None
    assert stored.revoked_at == clock.now()

    me = await client.get("/api/v1/users/me")
    assert_response(me, 401)


async def test_logout_without_a_cookie_is_idempotent(client: AsyncClient) -> None:
    response = await client.delete("/api/v1/auth/sessions/current")

    assert_response(response, 204)


async def test_logout_all_revokes_every_session(
    client: AsyncClient,
    db_session: AsyncSession,
    email_sender: FakeEmailSender,
) -> None:
    signed_in = await sign_in(client, email_sender)
    assert_response(signed_in, 201)

    user = await db_session.scalar(select(User).where(User.email == EMAIL))
    assert user is not None
    await create_auth_session(db_session, user, token=OTHER_TOKEN)

    response = await client.delete("/api/v1/auth/sessions")

    assert_response(response, 204)
    assert client.cookies.get("session") is None

    sessions = (
        await db_session.scalars(select(AuthSession).where(AuthSession.user_id == user.id))
    ).all()
    assert len(sessions) == 2
    assert all(stored.revoked_at is not None for stored in sessions)


async def test_logout_all_requires_authentication(client: AsyncClient) -> None:
    response = await client.delete("/api/v1/auth/sessions")

    assert_response(response, 401)
    assert response.json()["error"]["code"] == "unauthenticated"
