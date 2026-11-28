"""Use cases for sign-in codes and cookie sessions."""

import logging
from dataclasses import dataclass
from datetime import datetime, timedelta
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.auth import repository
from app.auth.emails import login_code_message
from app.auth.models import AuthTokenPurpose
from app.core.clock import Clock
from app.core.config import Settings
from app.core.email import EmailSender
from app.core.errors import Unauthorized
from app.core.ratelimit import CODE_PER_EMAIL, CODE_PER_IP, SESSION_PER_EMAIL, RateLimiter
from app.core.security import (
    codes_match,
    generate_numeric_code,
    generate_session_token,
    hash_code,
    hash_session_token,
)
from app.users import service as users_service
from app.users.models import UserStatus
from app.users.schemas import UserRead

logger = logging.getLogger(__name__)

LOGIN_CODE_LENGTH = 8

INVALID_CODE = (400, "invalid_code", "The code is invalid or expired.")
TOO_MANY_ATTEMPTS = (429, "too_many_attempts", "Too many attempts. Request a new code.")
ACCOUNT_UNAVAILABLE = (403, "account_unavailable", "This account cannot sign in.")


@dataclass(frozen=True)
class SessionIssued:
    user: UserRead
    token: str
    expires_at: datetime


@dataclass(frozen=True)
class SessionRejected:
    status_code: int
    code: str
    message: str


SessionResult = SessionIssued | SessionRejected


def _rejected(reason: tuple[int, str, str]) -> SessionRejected:
    status_code, code, message = reason
    return SessionRejected(status_code=status_code, code=code, message=message)


async def request_login_code(
    session: AsyncSession,
    *,
    email: str,
    ip: str | None,
    clock: Clock,
    sender: EmailSender,
    limiter: RateLimiter,
    settings: Settings,
) -> datetime:
    """Issue a fresh sign-in code, invalidating any previous one."""
    normalized_email = users_service.normalize_email(email)
    limiter.check(key=f"code:email:{normalized_email}", rule=CODE_PER_EMAIL)
    limiter.check(key=f"code:ip:{ip or 'unknown'}", rule=CODE_PER_IP)

    user = await users_service.get_or_create_pending(session, normalized_email)
    now = clock.now()
    expires_at = now + timedelta(minutes=settings.login_code_ttl_minutes)

    await repository.invalidate_pending_tokens(session, user.id, AuthTokenPurpose.LOGIN_CODE, now)
    code = generate_numeric_code(LOGIN_CODE_LENGTH)
    await repository.create_token(
        session,
        user_id=user.id,
        purpose=AuthTokenPurpose.LOGIN_CODE,
        token_hash=hash_code(code, settings.session_secret),
        expires_at=expires_at,
    )

    try:
        await sender.send(
            login_code_message(
                to=user.email,
                code=code,
                ttl_minutes=settings.login_code_ttl_minutes,
                locale=user.locale,
                name=user.name,
            )
        )
    except Exception:
        # Never reveal delivery problems: the response must stay identical.
        logger.exception("failed to send a sign-in code")

    return expires_at


async def create_session(
    session: AsyncSession,
    *,
    email: str,
    code: str,
    clock: Clock,
    limiter: RateLimiter,
    settings: Settings,
    user_agent: str | None,
    ip: str | None,
    current_token: str | None = None,
) -> SessionResult:
    normalized_email = users_service.normalize_email(email)
    limiter.check(key=f"session:email:{normalized_email}", rule=SESSION_PER_EMAIL)

    now = clock.now()
    user = await users_service.get_by_email(session, normalized_email)
    if user is None:
        return _rejected(INVALID_CODE)
    if user.status in (UserStatus.BLOCKED, UserStatus.DELETED):
        return _rejected(ACCOUNT_UNAVAILABLE)

    token = await repository.find_active_token(
        session,
        user_id=user.id,
        purpose=AuthTokenPurpose.LOGIN_CODE,
        now=now,
    )
    if token is None:
        return _rejected(INVALID_CODE)
    if token.attempts >= settings.login_code_max_attempts:
        return _rejected(TOO_MANY_ATTEMPTS)

    if not codes_match(code, token.token_hash, settings.session_secret):
        # The transaction commits this counter, so attempts cannot be reset
        # by simply retrying.
        token.attempts += 1
        await session.flush()
        if token.attempts >= settings.login_code_max_attempts:
            return _rejected(TOO_MANY_ATTEMPTS)
        return _rejected(INVALID_CODE)

    token.used_at = now
    if current_token is not None:
        previous = await repository.find_session_by_hash(session, hash_session_token(current_token))
        if previous is not None:
            await repository.revoke_session(session, previous, now)

    await users_service.mark_signed_in(session, user, now)

    session_token = generate_session_token()
    expires_at = now + timedelta(days=settings.session_ttl_days)
    await repository.create_session(
        session,
        user_id=user.id,
        token_hash=hash_session_token(session_token),
        expires_at=expires_at,
        user_agent=user_agent,
        ip=ip,
    )
    return SessionIssued(
        user=UserRead.model_validate(user),
        token=session_token,
        expires_at=expires_at,
    )


async def resolve_session(session: AsyncSession, *, token: str, now: datetime) -> UserRead:
    record = await repository.find_active_session(
        session,
        token_hash=hash_session_token(token),
        now=now,
    )
    if record is None:
        raise Unauthorized("Session is invalid or expired", code="unauthenticated")

    user = await users_service.get_for_session(session, record.user_id)
    if user is None:
        raise Unauthorized("Session is invalid or expired", code="unauthenticated")
    return user


async def revoke_current_session(session: AsyncSession, *, token: str, now: datetime) -> None:
    record = await repository.find_session_by_hash(session, hash_session_token(token))
    if record is not None:
        await repository.revoke_session(session, record, now)


async def revoke_all_sessions(session: AsyncSession, *, user_id: UUID, now: datetime) -> None:
    await repository.revoke_all_sessions(session, user_id, now)
