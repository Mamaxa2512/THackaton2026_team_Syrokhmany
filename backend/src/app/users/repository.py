"""Queries for the `users` aggregate only."""

from collections.abc import Sequence
from datetime import datetime
from typing import Any, cast
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.engine import CursorResult
from sqlalchemy.ext.asyncio import AsyncSession

from app.users.models import PushSubscription, User


class UserRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def find_by_email(self, email: str) -> User | None:
        return await self._session.scalar(select(User).where(User.email == email))

    async def find_by_id(self, user_id: UUID) -> User | None:
        return await self._session.get(User, user_id)

    async def find_many_by_ids(self, user_ids: Sequence[UUID]) -> Sequence[User]:
        if not user_ids:
            return []
        return (
            await self._session.scalars(
                select(User).where(User.id.in_(user_ids)).order_by(User.id.asc())
            )
        ).all()

    async def create(self, email: str) -> User:
        user = User(email=email)
        self._session.add(user)
        await self._session.flush()
        return user

    async def find_push_subscription_by_endpoint(
        self,
        user_id: UUID,
        endpoint: str,
    ) -> PushSubscription | None:
        return await self._session.scalar(
            select(PushSubscription).where(
                PushSubscription.user_id == user_id,
                PushSubscription.endpoint == endpoint,
            )
        )

    async def find_push_subscription(self, subscription_id: UUID) -> PushSubscription | None:
        return await self._session.get(PushSubscription, subscription_id)

    async def create_push_subscription(
        self,
        *,
        user_id: UUID,
        endpoint: str,
        p256dh: str,
        auth: str,
        user_agent: str | None,
    ) -> PushSubscription:
        subscription = PushSubscription(
            user_id=user_id,
            endpoint=endpoint,
            p256dh=p256dh,
            auth=auth,
            user_agent=user_agent,
        )
        self._session.add(subscription)
        await self._session.flush()
        return subscription

    async def list_active_push_subscriptions(
        self,
        user_id: UUID,
    ) -> Sequence[PushSubscription]:
        statement = (
            select(PushSubscription)
            .where(
                PushSubscription.user_id == user_id,
                PushSubscription.revoked_at.is_(None),
            )
            .order_by(
                PushSubscription.created_at.asc(),
                PushSubscription.id.asc(),
            )
        )
        return (await self._session.scalars(statement)).all()

    async def revoke_push_subscriptions_by_user_agent(
        self,
        user_id: UUID,
        user_agent: str,
        now: datetime,
    ) -> int:
        result = await self._session.execute(
            update(PushSubscription)
            .where(
                PushSubscription.user_id == user_id,
                PushSubscription.user_agent == user_agent,
                PushSubscription.revoked_at.is_(None),
            )
            .values(revoked_at=now)
        )
        return cast("CursorResult[Any]", result).rowcount or 0

    async def delete_push_subscription(self, subscription: PushSubscription) -> None:
        await self._session.delete(subscription)
        await self._session.flush()
