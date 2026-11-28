from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.constants import SESSION_COOKIE_NAME
from tests.factories import create_auth_session, create_push_subscription, create_user
from tests.support import FakeWebPushSender
from tests.utils import assert_response

TOKEN = "test-session-token"
USER_AGENT = "Mozilla/5.0 test-agent"


async def test_logout_revokes_subscriptions_of_the_current_device(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    user = await create_user(db_session)
    await create_auth_session(db_session, user, token=TOKEN, user_agent=USER_AGENT)
    current_device = await create_push_subscription(db_session, user, user_agent=USER_AGENT)
    other_device = await create_push_subscription(db_session, user, user_agent="other-browser")
    client.cookies.set(SESSION_COOKIE_NAME, TOKEN)

    response = await client.delete("/api/v1/auth/sessions/current")

    assert_response(response, 204)
    await db_session.refresh(current_device)
    await db_session.refresh(other_device)
    assert current_device.revoked_at is not None
    assert other_device.revoked_at is None


async def test_logout_without_a_session_does_not_revoke_anything(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    user = await create_user(db_session)
    subscription = await create_push_subscription(db_session, user, user_agent=USER_AGENT)

    response = await client.delete("/api/v1/auth/sessions/current")

    assert_response(response, 204)
    await db_session.refresh(subscription)
    assert subscription.revoked_at is None


async def test_a_gone_endpoint_is_revoked_by_the_dev_endpoint(
    client: AsyncClient,
    db_session: AsyncSession,
    web_push_sender: FakeWebPushSender,
) -> None:
    user = await create_user(db_session)
    await create_auth_session(db_session, user, token=TOKEN)
    subscription = await create_push_subscription(db_session, user)
    client.cookies.set(SESSION_COOKIE_NAME, TOKEN)
    web_push_sender.mark_gone(subscription.endpoint)

    response = await client.post(
        "/api/v1/dev/push-notifications",
        json={"subscriptionId": str(subscription.id)},
    )

    assert_response(response, 202)
    assert response.json()["status"] == "revoked"
    assert len(web_push_sender.sends) == 1
    await db_session.refresh(subscription)
    assert subscription.revoked_at is not None


async def test_a_delivered_push_leaves_the_subscription_active(
    client: AsyncClient,
    db_session: AsyncSession,
    web_push_sender: FakeWebPushSender,
) -> None:
    user = await create_user(db_session)
    await create_auth_session(db_session, user, token=TOKEN)
    subscription = await create_push_subscription(db_session, user)
    client.cookies.set(SESSION_COOKIE_NAME, TOKEN)

    response = await client.post(
        "/api/v1/dev/push-notifications",
        json={"subscriptionId": str(subscription.id)},
    )

    assert_response(response, 202)
    assert response.json()["status"] == "sent"
    assert web_push_sender.sends[0]["endpoint"] == subscription.endpoint
    await db_session.refresh(subscription)
    assert subscription.revoked_at is None


async def test_the_dev_endpoint_hides_another_users_subscription(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    user = await create_user(db_session)
    await create_auth_session(db_session, user, token=TOKEN)
    stranger = await create_user(db_session, email="stranger@example.com")
    foreign = await create_push_subscription(db_session, stranger)
    client.cookies.set(SESSION_COOKIE_NAME, TOKEN)

    response = await client.post(
        "/api/v1/dev/push-notifications",
        json={"subscriptionId": str(foreign.id)},
    )

    assert_response(response, 404)
