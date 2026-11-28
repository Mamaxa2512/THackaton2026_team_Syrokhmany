from datetime import timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import service
from app.core.errors import RateLimited
from app.core.ratelimit import CODE_PER_EMAIL, RateLimiter, RateLimitRule
from app.core.security import hash_password
from tests.auth.helpers import EMAIL, sign_in
from tests.factories import create_user
from tests.support import FakeEmailSender, FrozenClock
from tests.utils import assert_response

PASSWORD = "correct-password-123"
WRONG_PASSWORD = "wrong-password-123"


def test_limiter_allows_the_limit_then_rejects(clock: FrozenClock) -> None:
    limiter = RateLimiter(clock)
    rule = RateLimitRule(limit=2, window=timedelta(minutes=1))

    limiter.check(key="key", rule=rule)
    limiter.check(key="key", rule=rule)
    with pytest.raises(RateLimited):
        limiter.check(key="key", rule=rule)

    clock.advance(minutes=1, seconds=1)
    limiter.check(key="key", rule=rule)


async def test_the_sixth_code_request_is_rate_limited(
    client: AsyncClient,
    email_sender: FakeEmailSender,
) -> None:
    for _ in range(CODE_PER_EMAIL.limit):
        response = await client.post("/api/v1/auth/verification-codes", json={"email": EMAIL})
        assert_response(response, 202)

    sixth = await client.post("/api/v1/auth/verification-codes", json={"email": EMAIL})

    assert_response(sixth, 429)
    assert sixth.json()["error"]["code"] == "rate_limited"
    assert len(email_sender.messages) == CODE_PER_EMAIL.limit


async def test_limit_resets_after_the_window(
    client: AsyncClient,
    email_sender: FakeEmailSender,
    clock: FrozenClock,
) -> None:
    for _ in range(CODE_PER_EMAIL.limit):
        await client.post("/api/v1/auth/verification-codes", json={"email": EMAIL})

    clock.advance(minutes=16)
    response = await client.post("/api/v1/auth/verification-codes", json={"email": EMAIL})

    assert_response(response, 202)


async def test_the_code_request_is_limited_per_ip(
    client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        service,
        "CODE_PER_IP",
        RateLimitRule(limit=2, window=timedelta(minutes=15)),
    )

    first = await client.post("/api/v1/auth/verification-codes", json={"email": "one@example.com"})
    second = await client.post("/api/v1/auth/verification-codes", json={"email": "two@example.com"})
    third = await client.post(
        "/api/v1/auth/verification-codes", json={"email": "three@example.com"}
    )

    assert_response(first, 202)
    assert_response(second, 202)
    assert_response(third, 429)


async def test_password_session_creation_is_limited_per_client_ip(
    client: AsyncClient,
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    await create_user(db_session, email=EMAIL, password_hash=hash_password(PASSWORD))
    monkeypatch.setattr(
        service,
        "PASSWORD_SESSION_PER_IP",
        RateLimitRule(limit=2, window=timedelta(minutes=15)),
    )

    payload = {"email": EMAIL, "password": WRONG_PASSWORD}
    first = await client.post("/api/v1/auth/sessions", json=payload)
    second = await client.post("/api/v1/auth/sessions", json=payload)
    third = await client.post("/api/v1/auth/sessions", json=payload)

    assert_response(first, 401)
    assert_response(second, 401)
    assert_response(third, 429)
    assert third.json()["error"]["code"] == RateLimited.code


async def test_code_session_creation_ignores_the_password_ip_rule(
    client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        service,
        "PASSWORD_SESSION_PER_IP",
        RateLimitRule(limit=1, window=timedelta(minutes=15)),
    )

    responses = [
        await client.post(
            "/api/v1/auth/sessions",
            json={"email": f"code-{index}@example.com", "code": "12345678"},
        )
        for index in range(3)
    ]

    for response in responses:
        assert_response(response, 400)
        assert response.json()["error"]["code"] == "invalid_code"


async def test_session_creation_is_rate_limited(
    client: AsyncClient,
    email_sender: FakeEmailSender,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        service,
        "SESSION_PER_EMAIL",
        RateLimitRule(limit=2, window=timedelta(minutes=15)),
    )

    assert_response(await sign_in(client, email_sender), 201)
    assert_response(await sign_in(client, email_sender), 201)

    third = await client.post("/api/v1/auth/sessions", json={"email": EMAIL, "code": "12345678"})

    assert_response(third, 429)
    assert third.json()["error"]["code"] == "rate_limited"
