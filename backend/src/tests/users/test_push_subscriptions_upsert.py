from datetime import UTC, datetime
from typing import Any

from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.users.models import PushSubscription
from tests.factories import create_push_subscription, create_user
from tests.utils import assert_response, sign_in

ENDPOINT = "https://push.example.com/send/abc123"
SUBSCRIPTION: dict[str, Any] = {
    "endpoint": ENDPOINT,
    "keys": {"p256dh": "p256dh-key", "auth": "auth-key"},
}


async def test_reregistering_the_same_endpoint_reactivates_it(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    user = await create_user(db_session)
    await sign_in(client, db_session, user)
    revoked = await create_push_subscription(
        db_session,
        user,
        endpoint=ENDPOINT,
        revoked_at=datetime(2025, 1, 1, tzinfo=UTC),
    )

    response = await client.post("/api/v1/users/me/push-subscriptions", json=SUBSCRIPTION)

    assert_response(response, 201)
    body = response.json()
    assert body["id"] == str(revoked.id)
    stored = await db_session.get(PushSubscription, revoked.id)
    assert stored is not None
    assert stored.revoked_at is None
    assert stored.p256dh == "p256dh-key"


async def test_duplicate_registration_keeps_a_single_row(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    user = await create_user(db_session)
    await sign_in(client, db_session, user)

    first = await client.post("/api/v1/users/me/push-subscriptions", json=SUBSCRIPTION)
    second = await client.post(
        "/api/v1/users/me/push-subscriptions",
        json={
            "endpoint": SUBSCRIPTION["endpoint"],
            "keys": {"p256dh": "rotated-p256dh", "auth": "rotated-auth"},
        },
    )

    assert_response(first, 201)
    assert_response(second, 201)
    rows = (
        await db_session.scalars(
            select(PushSubscription).where(PushSubscription.endpoint == SUBSCRIPTION["endpoint"])
        )
    ).all()
    assert len(rows) == 1
    assert rows[0].p256dh == "rotated-p256dh"


async def test_registering_requires_authentication(client: AsyncClient) -> None:
    response = await client.post("/api/v1/users/me/push-subscriptions", json=SUBSCRIPTION)

    assert_response(response, 401)
    assert response.json()["error"]["code"] == "unauthenticated"
