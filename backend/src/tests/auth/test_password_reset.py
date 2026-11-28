from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.constants import SESSION_COOKIE_NAME
from app.auth.models import AuthSession, AuthToken
from app.core.config import get_settings
from app.core.security import hash_password, password_matches
from app.users.models import User
from tests.auth.helpers import EMAIL
from tests.factories import create_auth_session, create_user
from tests.support import FakeEmailSender, FrozenClock
from tests.utils import assert_response

OLD_PASSWORD = "old-password-123"
NEW_PASSWORD = "new-password-456"
TOKEN_ONE = "reset-test-token-one"
TOKEN_TWO = "reset-test-token-two"


async def request_reset_code(
    client: AsyncClient,
    email_sender: FakeEmailSender,
    *,
    email: str = EMAIL,
) -> str:
    response = await client.post(
        "/api/v1/auth/password-reset-codes",
        json={"email": email},
    )
    assert_response(response, 202)
    return email_sender.last_code()


async def test_reset_changes_the_password_and_revokes_every_session(
    client: AsyncClient,
    db_session: AsyncSession,
    email_sender: FakeEmailSender,
    clock: FrozenClock,
) -> None:
    user = await create_user(
        db_session,
        email=EMAIL,
        password_hash=hash_password(OLD_PASSWORD),
    )
    await create_auth_session(db_session, user, token=TOKEN_ONE, now=clock.now())
    await create_auth_session(db_session, user, token=TOKEN_TWO, now=clock.now())
    client.cookies.set(SESSION_COOKIE_NAME, TOKEN_ONE, path="/")

    code = await request_reset_code(client, email_sender)
    response = await client.post(
        "/api/v1/auth/password-resets",
        json={"email": EMAIL, "code": code, "newPassword": NEW_PASSWORD},
    )

    assert_response(response, 204)
    assert "Max-Age=0" in response.headers["set-cookie"]

    await db_session.refresh(user)
    assert user.password_hash is not None
    assert password_matches(NEW_PASSWORD, user.password_hash)
    assert not password_matches(OLD_PASSWORD, user.password_hash)

    sessions = (
        await db_session.scalars(select(AuthSession).where(AuthSession.user_id == user.id))
    ).all()
    assert len(sessions) == 2
    assert all(session.revoked_at == clock.now() for session in sessions)

    signed_in = await client.post(
        "/api/v1/auth/sessions",
        json={"email": EMAIL, "password": NEW_PASSWORD},
    )
    assert_response(signed_in, 201)


async def test_an_unknown_email_gets_the_same_response_and_no_email(
    client: AsyncClient,
    db_session: AsyncSession,
    email_sender: FakeEmailSender,
) -> None:
    await create_user(db_session, email=EMAIL)

    known = await client.post(
        "/api/v1/auth/password-reset-codes",
        json={"email": EMAIL},
    )
    unknown = await client.post(
        "/api/v1/auth/password-reset-codes",
        json={"email": "nobody@example.com"},
    )

    assert_response(known, 202)
    assert_response(unknown, 202)
    assert known.json() == unknown.json()
    assert len(email_sender.messages) == 1
    assert email_sender.messages[0].to == EMAIL


async def test_a_wrong_reset_code_does_not_change_the_password(
    client: AsyncClient,
    db_session: AsyncSession,
    email_sender: FakeEmailSender,
) -> None:
    user = await create_user(
        db_session,
        email=EMAIL,
        password_hash=hash_password(OLD_PASSWORD),
    )
    code = await request_reset_code(client, email_sender)
    wrong = "00000000" if code != "00000000" else "11111111"

    response = await client.post(
        "/api/v1/auth/password-resets",
        json={"email": EMAIL, "code": wrong, "newPassword": NEW_PASSWORD},
    )

    assert_response(response, 400)
    assert response.json()["error"]["code"] == "invalid_code"
    await db_session.refresh(user)
    assert user.password_hash is not None
    assert password_matches(OLD_PASSWORD, user.password_hash)


async def test_an_expired_reset_code_is_rejected(
    client: AsyncClient,
    db_session: AsyncSession,
    email_sender: FakeEmailSender,
    clock: FrozenClock,
) -> None:
    user = await create_user(
        db_session,
        email=EMAIL,
        password_hash=hash_password(OLD_PASSWORD),
    )
    code = await request_reset_code(client, email_sender)
    clock.advance(minutes=get_settings().login_code_ttl_minutes + 1)

    response = await client.post(
        "/api/v1/auth/password-resets",
        json={"email": EMAIL, "code": code, "newPassword": NEW_PASSWORD},
    )

    assert_response(response, 400)
    await db_session.refresh(user)
    assert user.password_hash is not None
    assert password_matches(OLD_PASSWORD, user.password_hash)


async def test_a_reset_code_cannot_be_replayed(
    client: AsyncClient,
    db_session: AsyncSession,
    email_sender: FakeEmailSender,
) -> None:
    await create_user(
        db_session,
        email=EMAIL,
        password_hash=hash_password(OLD_PASSWORD),
    )
    code = await request_reset_code(client, email_sender)
    payload = {"email": EMAIL, "code": code, "newPassword": NEW_PASSWORD}

    first = await client.post("/api/v1/auth/password-resets", json=payload)
    replay = await client.post("/api/v1/auth/password-resets", json=payload)

    assert_response(first, 204)
    assert_response(replay, 400)
    assert replay.json()["error"]["code"] == "invalid_code"


async def test_a_rejected_attempt_is_committed_with_the_request(
    transactional_client: AsyncClient,
    db_session: AsyncSession,
    email_sender: FakeEmailSender,
) -> None:
    user = await create_user(
        db_session,
        email=EMAIL,
        password_hash=hash_password(OLD_PASSWORD),
    )
    original_hash = user.password_hash
    code = await request_reset_code(transactional_client, email_sender)
    wrong = "00000000" if code != "00000000" else "11111111"

    async def stored_state() -> tuple[int, str | None]:
        token = await db_session.scalar(
            select(AuthToken)
            .where(AuthToken.user_id == user.id)
            .execution_options(populate_existing=True)
        )
        stored_user = await db_session.scalar(
            select(User).where(User.id == user.id).execution_options(populate_existing=True)
        )
        assert token is not None
        assert stored_user is not None
        return token.attempts, stored_user.password_hash

    for expected_attempts in (1, 2, 3, 4):
        response = await transactional_client.post(
            "/api/v1/auth/password-resets",
            json={"email": EMAIL, "code": wrong, "newPassword": NEW_PASSWORD},
        )
        assert_response(response, 400)
        assert response.json()["error"]["code"] == "invalid_code"
        attempts, stored_hash = await stored_state()
        assert attempts == expected_attempts
        assert stored_hash == original_hash

    limited = await transactional_client.post(
        "/api/v1/auth/password-resets",
        json={"email": EMAIL, "code": wrong, "newPassword": NEW_PASSWORD},
    )
    assert_response(limited, 429)
    assert limited.json()["error"]["code"] == "too_many_attempts"
    attempts, stored_hash = await stored_state()
    assert attempts == 5
    assert stored_hash == original_hash

    blocked = await transactional_client.post(
        "/api/v1/auth/password-resets",
        json={"email": EMAIL, "code": code, "newPassword": NEW_PASSWORD},
    )
    assert_response(blocked, 429)
    assert blocked.json()["error"]["code"] == "too_many_attempts"
    attempts, stored_hash = await stored_state()
    assert attempts == 5
    assert stored_hash == original_hash


async def test_the_attempt_limit_blocks_even_the_correct_reset_code(
    client: AsyncClient,
    db_session: AsyncSession,
    email_sender: FakeEmailSender,
) -> None:
    await create_user(
        db_session,
        email=EMAIL,
        password_hash=hash_password(OLD_PASSWORD),
    )
    code = await request_reset_code(client, email_sender)
    wrong = "00000000" if code != "00000000" else "11111111"

    for _ in range(4):
        response = await client.post(
            "/api/v1/auth/password-resets",
            json={"email": EMAIL, "code": wrong, "newPassword": NEW_PASSWORD},
        )
        assert_response(response, 400)

    limited = await client.post(
        "/api/v1/auth/password-resets",
        json={"email": EMAIL, "code": wrong, "newPassword": NEW_PASSWORD},
    )
    blocked = await client.post(
        "/api/v1/auth/password-resets",
        json={"email": EMAIL, "code": code, "newPassword": NEW_PASSWORD},
    )

    assert_response(limited, 429)
    assert_response(blocked, 429)
    assert blocked.json()["error"]["code"] == "too_many_attempts"
