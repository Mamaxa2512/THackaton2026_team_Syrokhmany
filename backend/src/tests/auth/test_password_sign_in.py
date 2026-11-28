from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.models import AuthSession
from app.core.security import hash_password
from app.users.models import UserStatus
from tests.auth.helpers import EMAIL, sign_in
from tests.factories import create_user
from tests.support import FakeEmailSender
from tests.utils import assert_response

PASSWORD = "organizer-password-123"


async def test_wrong_password_does_not_reveal_whether_the_account_exists(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await create_user(
        db_session,
        email=EMAIL,
        password_hash=hash_password(PASSWORD),
    )

    known = await client.post(
        "/api/v1/auth/sessions",
        json={"email": EMAIL, "password": "wrong-password"},
    )
    unknown = await client.post(
        "/api/v1/auth/sessions",
        json={"email": "nobody@example.com", "password": "wrong-password"},
    )

    assert_response(known, 401)
    assert_response(unknown, 401)
    assert known.json() == unknown.json()
    assert known.json()["error"]["code"] == "invalid_credentials"
    assert await db_session.scalar(select(AuthSession)) is None


async def test_a_user_without_a_password_cannot_sign_in_with_one(
    client: AsyncClient,
    db_session: AsyncSession,
    email_sender: FakeEmailSender,
) -> None:
    await create_user(db_session, email=EMAIL)

    password_login = await client.post(
        "/api/v1/auth/sessions",
        json={"email": EMAIL, "password": PASSWORD},
    )

    assert_response(password_login, 401)
    assert password_login.json()["error"]["code"] == "invalid_credentials"

    code_login = await sign_in(client, email_sender)

    assert_response(code_login, 201)


async def test_the_code_flow_still_works_when_a_password_exists(
    client: AsyncClient,
    db_session: AsyncSession,
    email_sender: FakeEmailSender,
) -> None:
    await create_user(
        db_session,
        email=EMAIL,
        password_hash=hash_password(PASSWORD),
    )

    response = await sign_in(client, email_sender)

    assert_response(response, 201)
    assert response.json()["user"]["email"] == EMAIL
    assert "passwordHash" not in response.text


async def test_a_blocked_user_cannot_sign_in_with_a_password(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await create_user(
        db_session,
        email=EMAIL,
        status=UserStatus.BLOCKED,
        password_hash=hash_password(PASSWORD),
    )

    response = await client.post(
        "/api/v1/auth/sessions",
        json={"email": EMAIL, "password": PASSWORD},
    )

    assert_response(response, 403)
    assert response.json()["error"]["code"] == "account_unavailable"


async def test_a_session_needs_exactly_one_credential(client: AsyncClient) -> None:
    missing = await client.post("/api/v1/auth/sessions", json={"email": EMAIL})
    both = await client.post(
        "/api/v1/auth/sessions",
        json={"email": EMAIL, "code": "12345678", "password": PASSWORD},
    )

    assert_response(missing, 422)
    assert_response(both, 422)
