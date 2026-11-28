"""Queries for the `auth` aggregate only."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.models import AuthSession, AuthToken, AuthTokenPurpose


class AuthRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def invalidate_pending_tokens(
        self,
        user_id: UUID,
        purpose: AuthTokenPurpose,
        now: datetime,
    ) -> None:
        """Mark every unused token of this purpose as used."""
        await self._session.execute(
            update(AuthToken)
            .where(
                AuthToken.user_id == user_id,
                AuthToken.purpose == purpose,
                AuthToken.used_at.is_(None),
            )
            .values(used_at=now)
        )

    async def create_token(
        self,
        *,
        user_id: UUID,
        purpose: AuthTokenPurpose,
        token_hash: str,
        expires_at: datetime,
    ) -> AuthToken:
        token = AuthToken(
            user_id=user_id,
            purpose=purpose,
            token_hash=token_hash,
            expires_at=expires_at,
        )
        self._session.add(token)
        await self._session.flush()
        return token

    async def find_active_token(
        self,
        *,
        user_id: UUID,
        purpose: AuthTokenPurpose,
        now: datetime,
    ) -> AuthToken | None:
        return await self._session.scalar(
            select(AuthToken)
            .where(
                AuthToken.user_id == user_id,
                AuthToken.purpose == purpose,
                AuthToken.used_at.is_(None),
                AuthToken.expires_at > now,
            )
            # Lock the row until the request commits. Under READ COMMITTED a
            # concurrent request waits here and re-evaluates `used_at IS NULL`
            # afterwards, so the code can be consumed only once.
            .with_for_update()
            .order_by(AuthToken.created_at.desc())
            .limit(1)
        )

    async def create_session(
        self,
        *,
        user_id: UUID,
        token_hash: str,
        expires_at: datetime,
        user_agent: str | None,
        ip: str | None,
    ) -> AuthSession:
        auth_session = AuthSession(
            user_id=user_id,
            token_hash=token_hash,
            expires_at=expires_at,
            user_agent=user_agent,
            ip=ip,
        )
        self._session.add(auth_session)
        await self._session.flush()
        return auth_session

    async def find_session_by_hash(self, token_hash: str) -> AuthSession | None:
        return await self._session.scalar(
            select(AuthSession).where(AuthSession.token_hash == token_hash)
        )

    async def find_active_session(
        self,
        *,
        token_hash: str,
        now: datetime,
    ) -> AuthSession | None:
        return await self._session.scalar(
            select(AuthSession).where(
                AuthSession.token_hash == token_hash,
                AuthSession.revoked_at.is_(None),
                AuthSession.expires_at > now,
            )
        )

    async def revoke_session(self, auth_session: AuthSession, now: datetime) -> None:
        if auth_session.revoked_at is None:
            auth_session.revoked_at = now
            await self._session.flush()

    async def revoke_all_sessions(self, user_id: UUID, now: datetime) -> None:
        await self._session.execute(
            update(AuthSession)
            .where(AuthSession.user_id == user_id, AuthSession.revoked_at.is_(None))
            .values(revoked_at=now)
        )
