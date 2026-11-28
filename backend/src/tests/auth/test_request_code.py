from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.models import AuthToken, AuthTokenPurpose
from app.core.config import get_settings
from app.core.security import hash_code
from app.users.models import User, UserStatus
from tests.support import FakeEmailSender
from tests.utils import assert_response


async def test_request_creates_pending_user_and_sends_a_code(
    client: AsyncClient,
    db_session: AsyncSession,
    email_sender: FakeEmailSender,
) -> None:
    response = await client.post(
        "/api/v1/auth/verification-codes",
        json={"email": "New.Attendee@Example.com"},
    )

    assert_response(response, 202)
    user = await db_session.scalar(select(User).where(User.email == "new.attendee@example.com"))
    assert user is not None
    assert user.status is UserStatus.PENDING
    assert user.email_verified_at is None

    assert len(email_sender.messages) == 1
    assert email_sender.messages[0].to == "new.attendee@example.com"
    code = email_sender.last_code()
    assert len(code) == 8

    token = await db_session.scalar(select(AuthToken).where(AuthToken.user_id == user.id))
    assert token is not None
    assert token.purpose is AuthTokenPurpose.LOGIN_CODE
    assert token.token_hash == hash_code(code, get_settings().session_secret)
    assert code not in token.token_hash


async def test_a_new_code_invalidates_the_previous_one(
    client: AsyncClient,
    db_session: AsyncSession,
    email_sender: FakeEmailSender,
) -> None:
    payload = {"email": "attendee@example.com"}
    await client.post("/api/v1/auth/verification-codes", json=payload)
    first_code = email_sender.last_code()
    await client.post("/api/v1/auth/verification-codes", json=payload)
    second_code = email_sender.last_code()

    secret = get_settings().session_secret
    first = await db_session.scalar(
        select(AuthToken).where(AuthToken.token_hash == hash_code(first_code, secret))
    )
    second = await db_session.scalar(
        select(AuthToken).where(AuthToken.token_hash == hash_code(second_code, secret))
    )
    assert first is not None
    assert second is not None
    assert first.used_at is not None
    assert second.used_at is None


async def test_the_response_does_not_reveal_whether_the_email_exists(
    client: AsyncClient,
    email_sender: FakeEmailSender,
) -> None:
    first = await client.post(
        "/api/v1/auth/verification-codes", json={"email": "known@example.com"}
    )
    second = await client.post(
        "/api/v1/auth/verification-codes", json={"email": "unknown@example.com"}
    )

    assert_response(first, 202)
    assert_response(second, 202)
    assert first.json() == second.json()


async def test_delivery_failure_still_returns_202(
    client: AsyncClient,
    email_sender: FakeEmailSender,
) -> None:
    email_sender.fail = True

    response = await client.post(
        "/api/v1/auth/verification-codes", json={"email": "attendee@example.com"}
    )

    assert_response(response, 202)
    assert response.json()["expiresAt"] is not None


async def test_an_invalid_email_is_rejected(client: AsyncClient) -> None:
    response = await client.post("/api/v1/auth/verification-codes", json={"email": "not-an-email"})

    assert_response(response, 422)
    assert response.json()["error"]["code"] == "validation_error"
