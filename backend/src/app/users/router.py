"""HTTP endpoints for the current user's devices: Web Push subscriptions."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response, status

from app.auth.dependencies import CurrentUserDep
from app.core.dependencies import ClockDep, SessionDep
from app.users.schemas import (
    PushSubscriptionCreate,
    PushSubscriptionRead,
    UserProfileRead,
    UserProfileUpdate,
)
from app.users.service import UserService

router = APIRouter()


def get_user_service(session: SessionDep) -> UserService:
    return UserService(session)


UserServiceDep = Annotated[UserService, Depends(get_user_service)]


@router.patch(
    "/users/me",
    response_model=UserProfileRead,
    summary="Update the current user's profile",
)
async def update_my_profile(
    payload: UserProfileUpdate,
    user: CurrentUserDep,
    user_service: UserServiceDep,
) -> UserProfileRead:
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
