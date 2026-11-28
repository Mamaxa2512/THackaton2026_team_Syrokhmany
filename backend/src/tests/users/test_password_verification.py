"""Password verification must cost the same for missing and existing users."""

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password
from app.users import service
from app.users.service import UserService
from tests.factories import create_user

UNKNOWN_EMAIL = "nobody@example.com"
NO_HASH_EMAIL = "no-hash@example.com"
HASHED_EMAIL = "hashed@example.com"
PASSWORD = "correct-horse-battery"


async def test_authentication_always_verifies_against_a_hash(
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[tuple[str, str]] = []

    def spy(password: str, password_hash: str) -> bool:
        calls.append((password, password_hash))
        return False

    monkeypatch.setattr(service, "password_matches", spy)
    users = UserService(db_session)

    assert await users.authenticate_with_password(UNKNOWN_EMAIL, PASSWORD) is None
    assert len(calls) == 1
    assert calls[0][1].startswith("$argon2id$")

    await create_user(db_session, email=NO_HASH_EMAIL)
    assert await users.authenticate_with_password(NO_HASH_EMAIL, PASSWORD) is None
    assert len(calls) == 2
    assert calls[1][1].startswith("$argon2id$")

    real_hash = hash_password(PASSWORD)
    await create_user(db_session, email=HASHED_EMAIL, password_hash=real_hash)
    assert await users.authenticate_with_password(HASHED_EMAIL, PASSWORD) is None
    assert calls[2] == (PASSWORD, real_hash)
