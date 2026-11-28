"""Use cases for the `users` aggregate."""

from collections.abc import Sequence
from datetime import datetime
from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import Forbidden, NotFound, Unauthorized
from app.core.security import hash_password, password_matches
from app.users.models import User, UserStatus
from app.users.repository import UserRepository
from app.users.schemas import UserRead


class UserService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._repository = UserRepository(session)

    @staticmethod
    def normalize_email(email: str) -> str:
        return email.strip().lower()

    async def get_by_email(self, email: str) -> User | None:
        return await self._repository.find_by_email(self.normalize_email(email))

    async def authenticate_with_password(self, email: str, password: str) -> User | None:
        """Return the user when the password matches; the hash never leaves this layer."""
        user = await self._repository.find_by_email(self.normalize_email(email))
        if user is None or user.password_hash is None:
            return None
        if not password_matches(password, user.password_hash):
            return None
        return user

    async def change_password(
        self,
        user_id: UUID,
        *,
        current_password: str | None,
        new_password: str,
    ) -> None:
        """Set the first password or replace an existing one."""
        user = await self._repository.find_by_id(user_id)
        if user is None:
            raise NotFound("User not found")
        if user.password_hash is not None and (
            current_password is None or not password_matches(current_password, user.password_hash)
        ):
            raise Unauthorized("Current password is incorrect", code="invalid_password")
        user.password_hash = hash_password(new_password)
        await self._session.flush()

    async def reset_password(self, user_id: UUID, new_password: str) -> None:
        """Replace a password after the caller verified an emailed reset code."""
        user = await self._repository.find_by_id(user_id)
        if user is None:
            raise NotFound("User not found")
        user.password_hash = hash_password(new_password)
        await self._session.flush()

    async def get_or_create_pending(self, email: str) -> User:
        normalized = self.normalize_email(email)
        user = await self._repository.find_by_email(normalized)
        if user is None:
            user = await self._repository.create(normalized)
        return user

    async def get_for_session(self, user_id: UUID) -> UserRead | None:
        user = await self._repository.find_by_id(user_id)
        if user is None or user.status in (UserStatus.BLOCKED, UserStatus.DELETED):
            return None
        return UserRead.model_validate(user)

    async def mark_signed_in(self, user: User, now: datetime) -> None:
        if user.status in (UserStatus.BLOCKED, UserStatus.DELETED):
            return
        user.status = UserStatus.ACTIVE
        if user.email_verified_at is None:
            user.email_verified_at = now
        user.last_login_at = now
        await self._session.flush()

    async def get_user(self, user_id: UUID) -> UserRead:
        user = await self._repository.find_by_id(user_id)
        if user is None:
            raise NotFound("User not found", code="user_not_found")
        return UserRead.model_validate(user)

    async def list_users(self, user_ids: Sequence[UUID]) -> list[UserRead]:
        """Return users by id; missing rows are skipped."""
        users = await self._repository.find_many_by_ids(user_ids)
        return [UserRead.model_validate(user) for user in users]

    async def list_notifiable_users(
        self,
        user_ids: Sequence[UUID],
    ) -> list[UserRead]:
        """Return active users with notifications enabled, in the given order."""
        users = await self._repository.find_many_by_ids(user_ids)
        by_id = {user.id: user for user in users}
        result: list[UserRead] = []
        for user_id in user_ids:
            user = by_id.get(user_id)
            if user is None or user.status != UserStatus.ACTIVE or not user.notifications_enabled:
                continue
            result.append(UserRead.model_validate(user))
        return result

    async def get_invitation_recipient(self, email: str) -> UserRead:
        """Resolve an invitation recipient without exposing ORM across domains."""
        try:
            async with self._session.begin_nested():
                user = await self.get_or_create_pending(email)
        except IntegrityError:
            existing = await self._repository.find_by_email(self.normalize_email(email))
            if existing is None:
                raise
            user = existing
        if user.status in (UserStatus.BLOCKED, UserStatus.DELETED):
            raise Forbidden("This user cannot be invited", code="recipient_unavailable")
        return UserRead.model_validate(user)
