"""Queries for the `users` aggregate only."""

from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.users.models import User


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
