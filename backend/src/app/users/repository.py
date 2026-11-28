"""Queries for the `users` aggregate only."""

from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.users.models import User


async def find_by_email(session: AsyncSession, email: str) -> User | None:
    return await session.scalar(select(User).where(User.email == email))


async def find_by_id(session: AsyncSession, user_id: UUID) -> User | None:
    return await session.get(User, user_id)


async def find_many_by_ids(session: AsyncSession, user_ids: Sequence[UUID]) -> Sequence[User]:
    if not user_ids:
        return []
    return (
        await session.scalars(select(User).where(User.id.in_(user_ids)).order_by(User.id.asc()))
    ).all()


async def create(session: AsyncSession, email: str) -> User:
    user = User(email=email)
    session.add(user)
    await session.flush()
    return user
