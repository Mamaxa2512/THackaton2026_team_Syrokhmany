from datetime import timedelta

from httpx import AsyncClient, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.models import AuthSession, AuthToken
from app.core.config import get_settings
from app.core.security import hash_session_token
from app.users.models import User, UserStatus
from tests.factories import create_login_token, create_user
from tests.support import FakeEmailSender, FrozenClock
from tests.utils import assert_response

EMAIL = "attendee@example.com"


async def request_code(
    client: AsyncClient,
    email_sender: FakeEmailSender,
    *,
    email: str = EMAIL,
) -> str:
    response = await client.post("/api/v1/auth/verification-codes", json={"email": email})
    assert_response(response, 202)
    return email_sender.last_code()


async def sign_in(
    client: AsyncClient,
    email_sender: FakeEmailSender,
    *,
    email: str = EMAIL,
) -> Response:
    code = await request_code(client, email_sender, email=email)
    return await client.post("/api/v1/auth/sessions", json={"email": email, "code": code})


async def test_sign_in_activates_the_user_and_sets_the_cookie(
    client: AsyncClient,
    db_session: AsyncSession,
    email_sender: FakeEmailSender,
    clock: FrozenClock,
) -> None:
    response = await sign_in(client, email_sender)

    assert_response(response, 201)
    body = response.json()
    assert body["user"]["email"] == EMAIL
    assert body["user"]["status"] == "ACTIVE"
    assert body["user"]["globalRole"] == "USER"
    assert body["user"]["emailVerifiedAt"] is not None

    cookie = response.headers["set-cookie"]
    assert "session=" in cookie
    assert "HttpOnly" in cookie
    assert "SameSite=lax" in cookie
    assert "Path=/" in cookie
    assert client.cookies.get("session") is not None

    user = await db_session.scalar(select(User).where(User.email == EMAIL))
    assert user is not None
    assert user.status is UserStatus.ACTIVE
    assert user.email_verified_at == clock.now()
    assert user.last_login_at == clock.now()

    stored = await db_session.scalar(select(AuthSession))
    assert stored is not None
    assert stored.token_hash == hash_session_token(client.cookies.get("session"))
    assert stored.expires_at == clock.now() + timedelta(days=get_settings().session_ttl_days)


async def test_wrong_code_increments_attempts(
    client: AsyncClient,
    db_session: AsyncSession,
    email_sender: FakeEmailSender,
) -> None:
    code = await request_code(client, email_sender)
    wrong = "00000000" if code != "00000000" else "11111111"

    for expected_attempts in (1, 2):
        response = await client.post("/api/v1/auth/sessions", json={"email": EMAIL, "code": wrong})
        assert_response(response, 400)
        assert response.json()["error"]["code"] == "invalid_code"

        user = await db_session.scalar(select(User).where(User.email == EMAIL))
        assert user is not None
        token = await db_session.scalar(select(AuthToken))
        assert token is not None
        await db_session.refresh(token)
        assert token.attempts == expected_attempts


async def test_the_attempt_limit_blocks_even_the_correct_code(
    client: AsyncClient,
    email_sender: FakeEmailSender,
) -> None:
    code = await request_code(client, email_sender)
    wrong = "00000000" if code != "00000000" else "11111111"

    for _ in range(4):
        response = await client.post("/api/v1/auth/sessions", json={"email": EMAIL, "code": wrong})
        assert_response(response, 400)

    limit = await client.post("/api/v1/auth/sessions", json={"email": EMAIL, "code": wrong})
    assert_response(limit, 429)
    assert limit.json()["error"]["code"] == "too_many_attempts"

    blocked = await client.post("/api/v1/auth/sessions", json={"email": EMAIL, "code": code})
    assert_response(blocked, 429)
    assert blocked.json()["error"]["code"] == "too_many_attempts"


async def test_an_expired_code_is_rejected(
    client: AsyncClient,
    email_sender: FakeEmailSender,
    clock: FrozenClock,
) -> None:
    code = await request_code(client, email_sender)
    clock.advance(minutes=get_settings().login_code_ttl_minutes + 1)

    response = await client.post("/api/v1/auth/sessions", json={"email": EMAIL, "code": code})

    assert_response(response, 400)
    assert response.json()["error"]["code"] == "invalid_code"


async def test_a_used_code_cannot_be_replayed(
    client: AsyncClient,
    email_sender: FakeEmailSender,
) -> None:
    code = await request_code(client, email_sender)
    first = await client.post("/api/v1/auth/sessions", json={"email": EMAIL, "code": code})
    assert_response(first, 201)

    replay = await client.post("/api/v1/auth/sessions", json={"email": EMAIL, "code": code})

    assert_response(replay, 400)
    assert replay.json()["error"]["code"] == "invalid_code"


async def test_an_unknown_email_does_not_create_a_user(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    response = await client.post(
        "/api/v1/auth/sessions",
        json={"email": "nobody@example.com", "code": "12345678"},
    )

    assert_response(response, 400)
    assert response.json()["error"]["code"] == "invalid_code"
    user = await db_session.scalar(select(User).where(User.email == "nobody@example.com"))
    assert user is None


async def test_a_blocked_user_cannot_sign_in(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    user = await create_user(
        db_session,
        email=EMAIL,
        status=UserStatus.BLOCKED,
    )
    await create_login_token(
        db_session,
        user,
        code="12345678",
        secret=get_settings().session_secret,
        now=clock.now(),
    )

    response = await client.post("/api/v1/auth/sessions", json={"email": EMAIL, "code": "12345678"})

    assert_response(response, 403)
    assert response.json()["error"]["code"] == "account_unavailable"


async def test_signing_in_again_rotates_the_previous_session(
    client: AsyncClient,
    db_session: AsyncSession,
    email_sender: FakeEmailSender,
) -> None:
    first = await sign_in(client, email_sender)
    assert_response(first, 201)
    previous_token = client.cookies.get("session")
    assert previous_token is not None

    second = await sign_in(client, email_sender)
    assert_response(second, 201)
    current_token = client.cookies.get("session")
    assert current_token is not None
    assert current_token != previous_token

    previous = await db_session.scalar(
        select(AuthSession).where(AuthSession.token_hash == hash_session_token(previous_token))
    )
    current = await db_session.scalar(
        select(AuthSession).where(AuthSession.token_hash == hash_session_token(current_token))
    )
    assert previous is not None
    assert previous.revoked_at is not None
    assert current is not None
    assert current.revoked_at is None


async def test_a_malformed_code_is_a_validation_error(client: AsyncClient) -> None:
    response = await client.post("/api/v1/auth/sessions", json={"email": EMAIL, "code": "1234"})

    assert_response(response, 422)
    assert response.json()["error"]["code"] == "validation_error"
