"""Independent edge tests for the auth hardening slice.

These tests deliberately exercise commit/rollback semantics, locking and the
public error contract without changing application code.
"""

import asyncio
import importlib.util
from datetime import timedelta
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.pool import NullPool

from app.auth import service
from app.auth.constants import SESSION_COOKIE_NAME
from app.auth.models import AuthSession, AuthToken, AuthTokenPurpose
from app.auth.repository import AuthRepository
from app.auth.service import AuthRejected, AuthService
from app.core.config import get_settings
from app.core.errors import RateLimited
from app.core.ratelimit import RateLimitRule
from app.core.security import (
    hash_code,
    hash_password,
    hash_session_token,
    password_matches,
)
from app.users.models import User, UserStatus
from tests.auth.helpers import EMAIL, request_code
from tests.factories import create, create_auth_session, create_user
from tests.support import FakeEmailSender, FrozenClock
from tests.utils import assert_response

OLD_PASSWORD = "old-password-123"
NEW_PASSWORD = "new-password-456"
FINAL_PASSWORD = "final-password-789"
WRONG_PASSWORD = "wrong-password-123"
TOKEN_ONE = "hardening-session-one"
TOKEN_TWO = "hardening-session-two"
TIMEOUT_SECONDS = 0.3


def _wrong_code(code: str) -> str:
    return "00000000" if code != "00000000" else "11111111"


async def _request_reset_code(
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


async def _reset(
    client: AsyncClient,
    code: str,
    *,
    password: str = NEW_PASSWORD,
    email: str = EMAIL,
):
    return await client.post(
        "/api/v1/auth/password-resets",
        json={"email": email, "code": code, "newPassword": password},
    )


async def _refresh_user(session: AsyncSession, user_id: UUID) -> User:
    user = await session.scalar(
        select(User).where(User.id == user_id).execution_options(populate_existing=True)
    )
    assert user is not None
    return user


async def _active_token(
    session: AsyncSession,
    user_id: UUID,
    *,
    purpose: AuthTokenPurpose = AuthTokenPurpose.RESET_PASSWORD,
) -> AuthToken:
    token = await session.scalar(
        select(AuthToken)
        .where(
            AuthToken.user_id == user_id,
            AuthToken.purpose == purpose,
            AuthToken.used_at.is_(None),
        )
        .order_by(AuthToken.created_at.desc())
        .limit(1)
        .execution_options(populate_existing=True)
    )
    assert token is not None
    return token


async def _token_count(session: AsyncSession, user_id: UUID) -> int:
    count = await session.scalar(
        select(func.count()).select_from(AuthToken).where(AuthToken.user_id == user_id)
    )
    assert count is not None
    return int(count)


async def test_wrong_reset_attempts_commit_one_by_one_and_block_the_correct_code(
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
    code = await _request_reset_code(transactional_client, email_sender)
    wrong = _wrong_code(code)

    for expected_attempts in (1, 2, 3, 4):
        response = await _reset(transactional_client, wrong)
        assert_response(response, 400)
        assert response.json()["error"]["code"] == "invalid_code"

        token = await _active_token(db_session, user.id)
        assert token.attempts == expected_attempts
        stored_user = await _refresh_user(db_session, user.id)
        assert stored_user.password_hash == original_hash

    limited = await _reset(transactional_client, wrong)
    assert_response(limited, 429)
    assert limited.json()["error"]["code"] == "too_many_attempts"

    token = await _active_token(db_session, user.id)
    assert token.attempts == 5
    stored_user = await _refresh_user(db_session, user.id)
    assert stored_user.password_hash == original_hash

    blocked = await _reset(transactional_client, code)
    assert_response(blocked, 429)
    assert blocked.json()["error"]["code"] == "too_many_attempts"

    token = await _active_token(db_session, user.id)
    assert token.attempts == 5
    stored_user = await _refresh_user(db_session, user.id)
    assert stored_user.password_hash == original_hash


async def test_a_fresh_reset_code_after_the_limit_changes_the_password_and_revokes_sessions(
    transactional_client: AsyncClient,
    db_session: AsyncSession,
    email_sender: FakeEmailSender,
    clock: FrozenClock,
) -> None:
    user = await create_user(
        db_session,
        email=EMAIL,
        password_hash=hash_password(OLD_PASSWORD),
    )
    expected_revocation = clock.now()
    await create_auth_session(db_session, user, token=TOKEN_ONE, now=expected_revocation)
    await create_auth_session(db_session, user, token=TOKEN_TWO, now=expected_revocation)

    code = await _request_reset_code(transactional_client, email_sender)
    wrong = _wrong_code(code)
    for _ in range(5):
        response = await _reset(transactional_client, wrong)
    assert_response(response, 429)
    assert (await _active_token(db_session, user.id)).attempts == 5

    fresh_code = await _request_reset_code(transactional_client, email_sender)
    fresh_token = await _active_token(db_session, user.id)
    assert fresh_token.attempts == 0
    assert fresh_token.token_hash == hash_code(fresh_code, get_settings().session_secret)

    tokens = (
        await db_session.scalars(
            select(AuthToken)
            .where(
                AuthToken.user_id == user.id,
                AuthToken.purpose == AuthTokenPurpose.RESET_PASSWORD,
            )
            .execution_options(populate_existing=True)
        )
    ).all()
    assert len(tokens) == 2
    assert sum(token.used_at is not None for token in tokens) == 1

    reset = await _reset(transactional_client, fresh_code)
    assert_response(reset, 204)

    stored_user = await _refresh_user(db_session, user.id)
    assert stored_user.password_hash is not None
    assert password_matches(NEW_PASSWORD, stored_user.password_hash)
    assert not password_matches(OLD_PASSWORD, stored_user.password_hash)

    sessions = (
        await db_session.scalars(
            select(AuthSession)
            .where(AuthSession.user_id == user.id)
            .execution_options(populate_existing=True)
        )
    ).all()
    assert len(sessions) == 2
    assert all(session.revoked_at == expected_revocation for session in sessions)

    transactional_client.cookies.set(SESSION_COOKIE_NAME, TOKEN_ONE)
    me = await transactional_client.get("/api/v1/users/me")
    assert_response(me, 401)


async def test_successful_reset_expires_the_cookie_and_consumes_the_reset_token(
    transactional_client: AsyncClient,
    db_session: AsyncSession,
    email_sender: FakeEmailSender,
) -> None:
    user = await create_user(
        db_session,
        email=EMAIL,
        password_hash=hash_password(OLD_PASSWORD),
    )
    code = await _request_reset_code(transactional_client, email_sender)

    response = await _reset(transactional_client, code)

    assert_response(response, 204)
    assert response.content == b""
    cookie = response.headers.get("set-cookie", "")
    assert "session=" in cookie
    assert "Max-Age=0" in cookie

    tokens = (
        await db_session.scalars(
            select(AuthToken)
            .where(
                AuthToken.user_id == user.id,
                AuthToken.purpose == AuthTokenPurpose.RESET_PASSWORD,
            )
            .execution_options(populate_existing=True)
        )
    ).all()
    assert len(tokens) == 1
    assert tokens[0].used_at is not None


@pytest.mark.parametrize("status", [UserStatus.BLOCKED, UserStatus.DELETED])
async def test_unavailable_user_reset_always_returns_invalid_code_without_a_token(
    transactional_client: AsyncClient,
    db_session: AsyncSession,
    email_sender: FakeEmailSender,
    status: UserStatus,
) -> None:
    user = await create_user(
        db_session,
        email=EMAIL,
        status=status,
        password_hash=hash_password(OLD_PASSWORD),
    )

    code_response = await transactional_client.post(
        "/api/v1/auth/password-reset-codes",
        json={"email": EMAIL},
    )
    assert_response(code_response, 202)
    assert email_sender.messages == []
    assert await _token_count(db_session, user.id) == 0

    response = await _reset(transactional_client, "12345678")

    assert_response(response, 400)
    assert response.json()["error"]["code"] == "invalid_code"
    assert await _token_count(db_session, user.id) == 0
    stored_user = await _refresh_user(db_session, user.id)
    assert password_matches(OLD_PASSWORD, stored_user.password_hash or "")


@pytest.mark.parametrize(
    "payload",
    [
        {"email": EMAIL, "code": "", "newPassword": NEW_PASSWORD},
        {"email": EMAIL, "code": "12345678", "newPassword": "short"},
    ],
)
async def test_invalid_reset_payload_does_not_consume_an_attempt(
    transactional_client: AsyncClient,
    db_session: AsyncSession,
    email_sender: FakeEmailSender,
    payload: dict[str, str],
) -> None:
    user = await create_user(
        db_session,
        email=EMAIL,
        password_hash=hash_password(OLD_PASSWORD),
    )
    await _request_reset_code(transactional_client, email_sender)

    response = await transactional_client.post(
        "/api/v1/auth/password-resets",
        json=payload,
    )

    assert_response(response, 422)
    assert response.json()["error"]["code"] == "validation_error"
    token = await _active_token(db_session, user.id)
    assert token.attempts == 0


async def test_concurrent_wrong_reset_attempts_keep_both_increments(
    clock: FrozenClock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    engine = create_async_engine(get_settings().database_url, poolclass=NullPool)
    now = clock.now()
    email = f"reset-race-{uuid4().hex}@example.com"
    code = "12345678"
    user_id: UUID | None = None

    async with AsyncSession(engine, expire_on_commit=False) as setup:
        user = await create_user(
            setup,
            email=email,
            password_hash=hash_password(OLD_PASSWORD),
        )
        await create(
            setup,
            AuthToken,
            user_id=user.id,
            purpose=AuthTokenPurpose.RESET_PASSWORD,
            token_hash=hash_code(code, get_settings().session_secret),
            expires_at=now + timedelta(minutes=10),
        )
        await setup.commit()
        user_id = user.id
        original_hash = user.password_hash

    # Make both requests reach the locked SELECT together. Without the row
    # lock both would read attempts=0 and one increment would be lost.
    original_find = AuthRepository.find_active_token
    barrier = asyncio.Barrier(2)

    async def synchronized_find(self: AuthRepository, **kwargs) -> AuthToken | None:
        await barrier.wait()
        return await original_find(self, **kwargs)

    monkeypatch.setattr(AuthRepository, "find_active_token", synchronized_find)

    session_a = AsyncSession(engine, expire_on_commit=False)
    session_b = AsyncSession(engine, expire_on_commit=False)
    try:

        async def attempt(session: AsyncSession) -> object:
            result = await AuthService(session).reset_password(
                email=email,
                code="00000000",
                new_password=NEW_PASSWORD,
                now=now,
                settings=get_settings(),
            )
            await session.commit()
            return result

        results = await asyncio.gather(attempt(session_a), attempt(session_b))
        for result in results:
            assert isinstance(result, AuthRejected)
            assert result.status_code == 400
            assert result.code == "invalid_code"

        assert user_id is not None
        async with AsyncSession(engine) as check:
            token = await check.scalar(select(AuthToken).where(AuthToken.user_id == user_id))
            assert token is not None
            assert token.attempts == 2

            stored_user = await check.scalar(select(User).where(User.id == user_id))
            assert stored_user is not None
            assert stored_user.password_hash == original_hash
    finally:
        await session_a.rollback()
        await session_b.rollback()
        await session_a.close()
        await session_b.close()
        if user_id is not None:
            async with AsyncSession(engine) as cleanup:
                await cleanup.execute(delete(AuthToken).where(AuthToken.user_id == user_id))
                await cleanup.execute(delete(AuthSession).where(AuthSession.user_id == user_id))
                await cleanup.execute(delete(User).where(User.id == user_id))
                await cleanup.commit()
        await engine.dispose()


async def test_login_code_attempts_stay_committed_and_a_fresh_code_starts_at_zero(
    transactional_client: AsyncClient,
    db_session: AsyncSession,
    email_sender: FakeEmailSender,
) -> None:
    user = await create_user(db_session, email=EMAIL)
    code = await request_code(transactional_client, email_sender)
    wrong = _wrong_code(code)

    for expected_attempts in (1, 2, 3, 4):
        response = await transactional_client.post(
            "/api/v1/auth/sessions",
            json={"email": EMAIL, "code": wrong},
        )
        assert_response(response, 400)
        assert response.json()["error"]["code"] == "invalid_code"

        token = await _active_token(
            db_session,
            user.id,
            purpose=AuthTokenPurpose.LOGIN_CODE,
        )
        assert token.attempts == expected_attempts

    limited = await transactional_client.post(
        "/api/v1/auth/sessions",
        json={"email": EMAIL, "code": wrong},
    )
    assert_response(limited, 429)
    assert limited.json()["error"]["code"] == "too_many_attempts"

    token = await _active_token(
        db_session,
        user.id,
        purpose=AuthTokenPurpose.LOGIN_CODE,
    )
    assert token.attempts == 5

    blocked = await transactional_client.post(
        "/api/v1/auth/sessions",
        json={"email": EMAIL, "code": code},
    )
    assert_response(blocked, 429)
    assert blocked.json()["error"]["code"] == "too_many_attempts"

    fresh_code = await request_code(transactional_client, email_sender)
    fresh_token = await _active_token(
        db_session,
        user.id,
        purpose=AuthTokenPurpose.LOGIN_CODE,
    )
    assert fresh_token.attempts == 0
    assert fresh_token.token_hash == hash_code(fresh_code, get_settings().session_secret)

    signed_in = await transactional_client.post(
        "/api/v1/auth/sessions",
        json={"email": EMAIL, "code": fresh_code},
    )
    assert_response(signed_in, 201)
    assert signed_in.json()["user"]["email"] == EMAIL


async def test_concurrent_replay_issues_only_one_session_and_the_loser_sees_none(
    clock: FrozenClock,
) -> None:
    engine = create_async_engine(get_settings().database_url, poolclass=NullPool)
    now = clock.now()
    email = f"replay-race-{uuid4().hex}@example.com"
    code = "12345678"
    user_id: UUID | None = None

    async with AsyncSession(engine, expire_on_commit=False) as setup:
        user = await create_user(setup, email=email)
        await create(
            setup,
            AuthToken,
            user_id=user.id,
            purpose=AuthTokenPurpose.LOGIN_CODE,
            token_hash=hash_code(code, get_settings().session_secret),
            expires_at=now + timedelta(minutes=10),
        )
        await setup.commit()
        user_id = user.id

    session_a = AsyncSession(engine, expire_on_commit=False)
    session_b = AsyncSession(engine, expire_on_commit=False)
    task: asyncio.Task[AuthToken | None] | None = None
    try:
        token = await AuthRepository(session_a).find_active_token(
            user_id=user_id,
            purpose=AuthTokenPurpose.LOGIN_CODE,
            now=now,
        )
        assert token is not None
        token.used_at = now
        await session_a.flush()
        await AuthRepository(session_a).create_session(
            user_id=user_id,
            token_hash=hash_session_token("winner-session"),
            expires_at=now + timedelta(days=1),
            user_agent=None,
            ip=None,
        )

        task = asyncio.create_task(
            AuthRepository(session_b).find_active_token(
                user_id=user_id,
                purpose=AuthTokenPurpose.LOGIN_CODE,
                now=now,
            )
        )
        done, _ = await asyncio.wait({task}, timeout=TIMEOUT_SECONDS)
        assert not done, "the second request must wait for the row lock"

        await session_a.commit()

        assert await asyncio.wait_for(task, timeout=5) is None
        task = None

        async with AsyncSession(engine) as check:
            sessions = (
                await check.scalars(select(AuthSession).where(AuthSession.user_id == user_id))
            ).all()
            assert len(sessions) == 1
            assert sessions[0].token_hash == hash_session_token("winner-session")
    finally:
        if task is not None and not task.done():
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
        await session_a.rollback()
        await session_b.rollback()
        await session_a.close()
        await session_b.close()
        if user_id is not None:
            async with AsyncSession(engine) as cleanup:
                await cleanup.execute(delete(AuthSession).where(AuthSession.user_id == user_id))
                await cleanup.execute(delete(AuthToken).where(AuthToken.user_id == user_id))
                await cleanup.execute(delete(User).where(User.id == user_id))
                await cleanup.commit()
        await engine.dispose()


async def test_password_session_ip_limit_is_shared_across_emails(
    client: AsyncClient,
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    await create_user(db_session, email=EMAIL, password_hash=hash_password(OLD_PASSWORD))
    monkeypatch.setattr(
        service,
        "PASSWORD_SESSION_PER_IP",
        RateLimitRule(limit=2, window=timedelta(minutes=15)),
    )

    payload = {"email": EMAIL, "password": WRONG_PASSWORD}
    first = await client.post("/api/v1/auth/sessions", json=payload)
    second = await client.post("/api/v1/auth/sessions", json=payload)
    third = await client.post("/api/v1/auth/sessions", json=payload)
    other_email = await client.post(
        "/api/v1/auth/sessions",
        json={"email": "other@example.com", "password": WRONG_PASSWORD},
    )

    assert_response(first, 401)
    assert_response(second, 401)
    assert_response(third, 429)
    assert third.json()["error"]["code"] == RateLimited.code
    assert_response(other_email, 429)
    assert other_email.json()["error"]["code"] == RateLimited.code


async def test_code_sessions_do_not_consume_the_password_ip_bucket(
    client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        service,
        "PASSWORD_SESSION_PER_IP",
        RateLimitRule(limit=2, window=timedelta(minutes=15)),
    )

    for index in range(3):
        response = await client.post(
            "/api/v1/auth/sessions",
            json={"email": f"code-{index}@example.com", "code": "12345678"},
        )
        assert_response(response, 400)
        assert response.json()["error"]["code"] == "invalid_code"


async def test_the_per_email_limit_is_checked_before_the_password_ip_bucket(
    client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        service,
        "SESSION_PER_EMAIL",
        RateLimitRule(limit=1, window=timedelta(minutes=15)),
    )
    monkeypatch.setattr(
        service,
        "PASSWORD_SESSION_PER_IP",
        RateLimitRule(limit=2, window=timedelta(minutes=15)),
    )

    first = await client.post(
        "/api/v1/auth/sessions",
        json={"email": EMAIL, "password": WRONG_PASSWORD},
    )
    limited_email = await client.post(
        "/api/v1/auth/sessions",
        json={"email": EMAIL, "password": WRONG_PASSWORD},
    )
    other_email = await client.post(
        "/api/v1/auth/sessions",
        json={"email": "other@example.com", "password": WRONG_PASSWORD},
    )

    assert_response(first, 401)
    assert_response(limited_email, 429)
    assert limited_email.json()["error"]["code"] == RateLimited.code
    # If the limited email had consumed an IP hit, this request would be 429.
    assert_response(other_email, 401)
    assert other_email.json()["error"]["code"] == "invalid_credentials"


async def test_password_session_without_an_ip_uses_the_unknown_bucket(
    db_session: AsyncSession,
    clock: FrozenClock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        service,
        "PASSWORD_SESSION_PER_IP",
        RateLimitRule(limit=1, window=timedelta(minutes=15)),
    )
    await create_user(db_session, email=EMAIL, password_hash=hash_password(OLD_PASSWORD))
    limiter = service.RateLimiter(clock)
    auth = AuthService(db_session)

    first = await auth.create_session(
        email=EMAIL,
        clock=clock,
        limiter=limiter,
        settings=get_settings(),
        user_agent=None,
        ip=None,
        password=WRONG_PASSWORD,
    )

    assert isinstance(first, AuthRejected)
    assert first.status_code == 401
    assert "session:password:ip:unknown" in limiter._hits

    with pytest.raises(RateLimited):
        await auth.create_session(
            email="other@example.com",
            clock=clock,
            limiter=limiter,
            settings=get_settings(),
            user_agent=None,
            ip=None,
            password=WRONG_PASSWORD,
        )


async def test_openapi_and_wire_contract_for_password_reset(
    client: AsyncClient,
    db_session: AsyncSession,
    email_sender: FakeEmailSender,
) -> None:
    spec = (await client.get("/openapi.json")).json()
    responses = spec["paths"]["/api/v1/auth/password-resets"]["post"]["responses"]
    assert {"204", "400", "429"} <= set(responses)

    user = await create_user(
        db_session,
        email=EMAIL,
        password_hash=hash_password(OLD_PASSWORD),
    )
    code = await _request_reset_code(client, email_sender)
    wrong = _wrong_code(code)

    bad = await _reset(client, wrong)
    assert_response(bad, 400)
    assert set(bad.json()) == {"error"}
    assert set(bad.json()["error"]) == {"code", "message"}
    assert "AuthRejected" not in bad.text

    for _ in range(3):
        await _reset(client, wrong)
    limited = await _reset(client, wrong)

    assert_response(limited, 429)
    assert set(limited.json()) == {"error"}
    assert set(limited.json()["error"]) == {"code", "message"}
    assert limited.json()["error"]["code"] == "too_many_attempts"
    assert "AuthRejected" not in limited.text

    fresh_code = await _request_reset_code(client, email_sender)
    success = await _reset(client, fresh_code)
    assert_response(success, 204)
    assert success.content == b""
    stored_user = await _refresh_user(db_session, user.id)
    assert password_matches(NEW_PASSWORD, stored_user.password_hash or "")


def test_removed_domain_exception_is_not_importable_or_imported() -> None:
    assert importlib.util.find_spec("app.auth.exceptions") is None

    source_root = Path(__file__).resolve().parents[2]
    files = list((source_root / "app").rglob("*.py"))
    assert files, "the application source scan must not be empty"
    offenders: list[str] = []
    for path in files:
        for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
            stripped = line.strip()
            if stripped.startswith(("import ", "from ")) and (
                "app.auth.exceptions" in stripped or "InvalidCode" in stripped
            ):
                offenders.append(f"{path.relative_to(source_root)}:{lineno}")
    assert offenders == []


async def test_regression_smoke_for_code_password_change_and_reset(
    client: AsyncClient,
    db_session: AsyncSession,
    email_sender: FakeEmailSender,
) -> None:
    await create_user(
        db_session,
        email=EMAIL,
        password_hash=hash_password(OLD_PASSWORD),
    )
    settings = get_settings()

    code = await request_code(client, email_sender)
    code_sign_in = await client.post(
        "/api/v1/auth/sessions",
        json={"email": EMAIL, "code": code},
    )
    assert_response(code_sign_in, 201)
    cookie = code_sign_in.headers["set-cookie"]
    assert "HttpOnly" in cookie
    assert "SameSite=lax" in cookie
    assert "Path=/" in cookie
    assert ("Secure" in cookie) is settings.cookie_secure

    logout = await client.delete("/api/v1/auth/sessions/current")
    assert_response(logout, 204)
    assert "Max-Age=0" in logout.headers["set-cookie"]

    password_sign_in = await client.post(
        "/api/v1/auth/sessions",
        json={"email": EMAIL, "password": OLD_PASSWORD},
    )
    assert_response(password_sign_in, 201)
    assert ("Secure" in password_sign_in.headers["set-cookie"]) is settings.cookie_secure

    changed = await client.put(
        "/api/v1/users/me/password",
        json={"currentPassword": OLD_PASSWORD, "newPassword": NEW_PASSWORD},
    )
    assert_response(changed, 204)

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

    reset_code = await _request_reset_code(client, email_sender)
    reset = await _reset(client, reset_code, password=FINAL_PASSWORD)
    assert_response(reset, 204)

    final_login = await client.post(
        "/api/v1/auth/sessions",
        json={"email": EMAIL, "password": FINAL_PASSWORD},
    )
    assert_response(final_login, 201)
