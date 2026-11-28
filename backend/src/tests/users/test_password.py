from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password, password_matches
from app.users.models import User
from tests.auth.helpers import EMAIL
from tests.factories import create_user
from tests.utils import assert_response, sign_in

OLD_PASSWORD = "old-password-123"
NEW_PASSWORD = "new-password-456"


async def test_set_a_first_password_and_sign_in_with_it(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    user = await create_user(db_session, email=EMAIL)
    await sign_in(client, db_session, user)

    response = await client.put(
        "/api/v1/users/me/password",
        json={"newPassword": NEW_PASSWORD},
    )

    assert_response(response, 204)
    await db_session.refresh(user)
    assert user.password_hash is not None
    assert user.password_hash != NEW_PASSWORD
    assert user.password_hash.startswith("$argon2id$")
    assert password_matches(NEW_PASSWORD, user.password_hash)

    client.cookies.clear()
    signed_in = await client.post(
        "/api/v1/auth/sessions",
        json={"email": EMAIL, "password": NEW_PASSWORD},
    )

    assert_response(signed_in, 201)
    assert signed_in.json()["user"]["email"] == EMAIL
    assert client.cookies.get("session") is not None


async def test_change_password_requires_the_current_password(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    user = await create_user(
        db_session,
        email=EMAIL,
        password_hash=hash_password(OLD_PASSWORD),
    )
    await sign_in(client, db_session, user)

    wrong = await client.put(
        "/api/v1/users/me/password",
        json={"currentPassword": "not-the-password", "newPassword": NEW_PASSWORD},
    )

    assert_response(wrong, 401)
    assert wrong.json()["error"]["code"] == "invalid_password"
    await db_session.refresh(user)
    assert user.password_hash is not None
    assert password_matches(OLD_PASSWORD, user.password_hash)

    changed = await client.put(
        "/api/v1/users/me/password",
        json={"currentPassword": OLD_PASSWORD, "newPassword": NEW_PASSWORD},
    )

    assert_response(changed, 204)
    await db_session.refresh(user)
    assert user.password_hash is not None
    assert password_matches(NEW_PASSWORD, user.password_hash)
    assert not password_matches(OLD_PASSWORD, user.password_hash)

    client.cookies.clear()
    old_login = await client.post(
        "/api/v1/auth/sessions",
        json={"email": EMAIL, "password": OLD_PASSWORD},
    )
    new_login = await client.post(
        "/api/v1/auth/sessions",
        json={"email": EMAIL, "password": NEW_PASSWORD},
    )

    assert_response(old_login, 401)
    assert_response(new_login, 201)


async def test_setting_a_password_requires_authentication(client: AsyncClient) -> None:
    response = await client.put(
        "/api/v1/users/me/password",
        json={"newPassword": NEW_PASSWORD},
    )

    assert_response(response, 401)


async def test_a_new_password_must_meet_the_minimum_length(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    user = await create_user(db_session, email=EMAIL)
    await sign_in(client, db_session, user)

    response = await client.put(
        "/api/v1/users/me/password",
        json={"newPassword": "short"},
    )

    assert_response(response, 422)
    stored = await db_session.scalar(select(User).where(User.id == user.id))
    assert stored is not None
    assert stored.password_hash is None
