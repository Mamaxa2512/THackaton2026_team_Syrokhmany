"""Use cases for the `users` aggregate."""

from collections.abc import Sequence
from datetime import datetime
from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import Forbidden, NotFound
from app.users import repository
from app.users.models import User, UserStatus
from app.users.schemas import UserRead


def normalize_email(email: str) -> str:
    return email.strip().lower()


async def get_by_email(session: AsyncSession, email: str) -> User | None:
    return await repository.find_by_email(session, normalize_email(email))


async def get_or_create_pending(session: AsyncSession, email: str) -> User:
    normalized = normalize_email(email)
    user = await repository.find_by_email(session, normalized)
    if user is None:
        user = await repository.create(session, normalized)
    return user


async def get_for_session(session: AsyncSession, user_id: UUID) -> UserRead | None:
    user = await repository.find_by_id(session, user_id)
    if user is None or user.status in (UserStatus.BLOCKED, UserStatus.DELETED):
        return None
    return UserRead.model_validate(user)


async def get_user(session: AsyncSession, user_id: UUID) -> UserRead:
    user = await repository.find_by_id(session, user_id)
    if user is None:
        raise NotFound("User not found")
    return UserRead.model_validate(user)


async def list_notifiable_users(
    session: AsyncSession,
    user_ids: Sequence[UUID],
) -> list[UserRead]:
    """Return active users with notifications enabled, in the given order."""
    users = await repository.find_many_by_ids(session, user_ids)
    by_id = {user.id: user for user in users}
    result: list[UserRead] = []
    for user_id in user_ids:
        user = by_id.get(user_id)
        if user is None or user.status != UserStatus.ACTIVE or not user.notifications_enabled:
            continue
        result.append(UserRead.model_validate(user))
    return result


async def mark_signed_in(session: AsyncSession, user: User, now: datetime) -> None:
    if user.status in (UserStatus.BLOCKED, UserStatus.DELETED):
        return
    user.status = UserStatus.ACTIVE
    if user.email_verified_at is None:
        user.email_verified_at = now
    user.last_login_at = now
    await session.flush()


async def get_invitation_recipient(session: AsyncSession, email: str) -> UserRead:
    """Resolve an invitation recipient without exposing ORM across domains."""
    try:
        async with session.begin_nested():
            user = await get_or_create_pending(session, email)
    except IntegrityError:
        existing = await repository.find_by_email(session, normalize_email(email))
        if existing is None:
            raise
        user = existing
    if user.status in (UserStatus.BLOCKED, UserStatus.DELETED):
        raise Forbidden("This user cannot be invited", code="recipient_unavailable")
    return UserRead.model_validate(user)
