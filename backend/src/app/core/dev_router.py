"""Development-only endpoints. Mounted only when `app_env` is `local`."""

import json
from uuid import UUID

from fastapi import APIRouter
from pydantic import BaseModel

from app.auth.dependencies import CurrentUserDep
from app.core.dependencies import ClockDep, SessionDep, SettingsDep, WebPushSenderDep
from app.core.errors import NotFound
from app.users.service import UserService

router = APIRouter(prefix="/dev", tags=["dev"])

TEST_PUSH_PAYLOAD = json.dumps({"title": "Test push", "body": "This is a test notification."})


class DevPushNotificationCreate(BaseModel):
    subscriptionId: UUID


@router.post(
    "/push-notifications",
    status_code=202,
    summary="Send a test Web Push to one of the caller's subscriptions",
)
async def send_test_push(
    payload: DevPushNotificationCreate,
    user: CurrentUserDep,
    clock: ClockDep,
    session: SessionDep,
    sender: WebPushSenderDep,
    settings: SettingsDep,
) -> dict[str, str]:
    if settings.app_env != "local":
        raise NotFound("Development endpoints are not available")
    user_service = UserService(session)
    subscription = await user_service.find_own_push_subscription(
        user_id=user.id,
        subscription_id=payload.subscriptionId,
    )
    delivery = await sender.send(
        endpoint=subscription.endpoint,
        p256dh=subscription.p256dh,
        auth=subscription.auth,
        payload=TEST_PUSH_PAYLOAD,
    )
    if delivery.gone:
        await user_service.revoke_push_subscription(subscription, now=clock.now())
    status = "sent" if delivery.delivered else ("revoked" if delivery.gone else "failed")
    return {"status": status}
