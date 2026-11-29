"""HTTP endpoints for the current user's profile and devices."""

from uuid import UUID

from fastapi import APIRouter, Request, Response, status

from app.auth.dependencies import CurrentUserDep
from app.core.dependencies import ClockDep
from app.users.dependencies import UserServiceDep
from app.users.schemas import PushSubscriptionCreate, PushSubscriptionRead, UserRead, UserUpdate

router = APIRouter()


@router.patch(
    "/users/me",
    response_model=UserRead,
    summary="Update the current user's profile",
)
async def update_current_user(
    payload: UserUpdate,
    user: CurrentUserDep,
    user_service: UserServiceDep,
) -> UserRead:
    return await user_service.update_profile(user.id, payload)


@router.post(
    "/users/me/push-subscriptions",
    status_code=status.HTTP_201_CREATED,
    response_model=PushSubscriptionRead,
    summary="Register a Web Push subscription for this browser",
)
async def create_push_subscription(
    payload: PushSubscriptionCreate,
    request: Request,
    response: Response,
    user: CurrentUserDep,
    clock: ClockDep,
    user_service: UserServiceDep,
) -> PushSubscriptionRead:
    subscription = await user_service.register_push_subscription(
        user_id=user.id,
        payload=payload,
        user_agent=request.headers.get("user-agent"),
        now=clock.now(),
    )
    response.headers["Location"] = f"/api/v1/users/me/push-subscriptions/{subscription.id}"
    return subscription


@router.delete(
    "/users/me/push-subscriptions/{subscription_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Remove one of the current user's push subscriptions",
)
async def delete_push_subscription(
    subscription_id: UUID,
    user: CurrentUserDep,
    user_service: UserServiceDep,
) -> None:
    await user_service.delete_push_subscription(user_id=user.id, subscription_id=subscription_id)
