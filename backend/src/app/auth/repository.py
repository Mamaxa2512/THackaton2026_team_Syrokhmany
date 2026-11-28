"""Queries for the `auth` aggregate only."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.models import AuthSession, AuthToken, AuthTokenPurpose


async def invalidate_pending_tokens(
    session: AsyncSession,
    user_id: UUID,
    purpose: AuthTokenPurpose,
    now: datetime,
) -> None:
    """Mark every unused token of this purpose as used."""
    await session.execute(
        update(AuthToken)
        .where(
            AuthToken.user_id == user_id,
            AuthToken.purpose == purpose,
            AuthToken.used_at.is_(None),
        )
        .values(used_at=now)
    )


async def create_token(
    session: AsyncSession,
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
    session.add(token)
    await session.flush()
    return token


async def find_active_token(
    session: AsyncSession,
    *,
    user_id: UUID,
    purpose: AuthTokenPurpose,
    now: datetime,
) -> AuthToken | None:
    return await session.scalar(
        select(AuthToken)
        .where(
            AuthToken.user_id == user_id,
            AuthToken.purpose == purpose,
            AuthToken.used_at.is_(None),
            AuthToken.expires_at > now,
        )
        .order_by(AuthToken.created_at.desc())
        .limit(1)
    )


async def create_session(
    session: AsyncSession,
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
    session.add(auth_session)
    await session.flush()
    return auth_session


async def find_session_by_hash(session: AsyncSession, token_hash: str) -> AuthSession | None:
    return await session.scalar(select(AuthSession).where(AuthSession.token_hash == token_hash))


async def find_active_session(
    session: AsyncSession,
    *,
    token_hash: str,
    now: datetime,
) -> AuthSession | None:
    return await session.scalar(
        select(AuthSession).where(
            AuthSession.token_hash == token_hash,
            AuthSession.revoked_at.is_(None),
            AuthSession.expires_at > now,
        )
    )


async def revoke_session(session: AsyncSession, auth_session: AuthSession, now: datetime) -> None:
    if auth_session.revoked_at is None:
        auth_session.revoked_at = now
        await session.flush()


async def revoke_all_sessions(session: AsyncSession, user_id: UUID, now: datetime) -> None:
    await session.execute(
        update(AuthSession)
        .where(AuthSession.user_id == user_id, AuthSession.revoked_at.is_(None))
        .values(revoked_at=now)
    )
