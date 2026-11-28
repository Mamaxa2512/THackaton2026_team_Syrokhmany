import logging
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.users.models import PushSubscription
from tests.factories import create_push_subscription, create_user
from tests.support import FakeWebPushSender
from tests.utils import assert_response, sign_in

ENDPOINT = "https://push.example.com/send/abc123"
SUBSCRIPTION: dict[str, Any] = {
    "endpoint": ENDPOINT,
    "keys": {"p256dh": "p256dh-key", "auth": "auth-key"},
}


async def test_registering_a_subscription_stores_it(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    user = await create_user(db_session)
    await sign_in(client, db_session, user)

    response = await client.post("/api/v1/users/me/push-subscriptions", json=SUBSCRIPTION)

    assert_response(response, 201)
    body = response.json()
    assert body["createdAt"]
    assert response.headers["location"].endswith(
        f"/api/v1/users/me/push-subscriptions/{body['id']}"
    )
    stored = await db_session.get(PushSubscription, body["id"])
    assert stored is not None
    assert stored.user_id == user.id
    assert stored.endpoint == SUBSCRIPTION["endpoint"]
    assert stored.p256dh == "p256dh-key"
    assert stored.auth == "auth-key"
    assert stored.revoked_at is None


async def test_an_unknown_subscription_returns_404_on_delete(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    user = await create_user(db_session)
    await sign_in(client, db_session, user)

    foreign_user = await create_user(db_session, email="other@example.com")
    foreign = await create_push_subscription(db_session, foreign_user)

    response = await client.delete(f"/api/v1/users/me/push-subscriptions/{foreign.id}")

    assert_response(response, 404)


async def test_deleting_a_subscription_removes_it(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    user = await create_user(db_session)
    await sign_in(client, db_session, user)
    subscription = await create_push_subscription(db_session, user)

    response = await client.delete(f"/api/v1/users/me/push-subscriptions/{subscription.id}")

    assert_response(response, 204)
    assert await db_session.get(PushSubscription, subscription.id) is None


async def test_endpoints_and_keys_never_reach_the_logs(
    client: AsyncClient,
    db_session: AsyncSession,
    web_push_sender: FakeWebPushSender,
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level(logging.DEBUG):
        user = await create_user(db_session)
        await sign_in(client, db_session, user)
        response = await client.post("/api/v1/users/me/push-subscriptions", json=SUBSCRIPTION)

    assert_response(response, 201)
    assert SUBSCRIPTION["endpoint"] not in caplog.text
    assert "p256dh-key" not in caplog.text
    assert "auth-key" not in caplog.text
