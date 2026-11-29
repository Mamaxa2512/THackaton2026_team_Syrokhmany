"""Use cases for sign-in codes and cookie sessions."""

import logging
from dataclasses import dataclass
from datetime import datetime, timedelta
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.emails import login_code_message, password_reset_message
from app.auth.models import AuthTokenPurpose
from app.auth.repository import AuthRepository
from app.core.clock import Clock
from app.core.config import Settings
from app.core.email import EmailSender
from app.core.errors import Unauthorized
from app.core.ratelimit import (
    CODE_PER_EMAIL,
    CODE_PER_IP,
    PASSWORD_SESSION_PER_IP,
    SESSION_PER_EMAIL,
    RateLimiter,
)
from app.core.security import (
    codes_match,
    generate_numeric_code,
    generate_session_token,
    hash_code,
    hash_session_token,
)
from app.users.models import User, UserStatus
from app.users.schemas import UserProfileRead, UserRead
from app.users.service import UserService

logger = logging.getLogger(__name__)

LOGIN_CODE_LENGTH = 8

INVALID_CODE = (400, "invalid_code", "The code is invalid or expired.")
TOO_MANY_ATTEMPTS = (429, "too_many_attempts", "Too many attempts. Request a new code.")
ACCOUNT_UNAVAILABLE = (403, "account_unavailable", "This account cannot sign in.")
INVALID_CREDENTIALS = (401, "invalid_credentials", "Invalid email or password.")


@dataclass(frozen=True)
class SessionIssued:
    user: UserProfileRead
    token: str
    expires_at: datetime


@dataclass(frozen=True)
class AuthRejected:
    status_code: int
    code: str
    message: str


SessionResult = SessionIssued | AuthRejected
PasswordResetResult = AuthRejected | None


class AuthService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._repository = AuthRepository(session)
        self._users = UserService(session)

    @staticmethod
    def _rejected(reason: tuple[int, str, str]) -> AuthRejected:
        status_code, code, message = reason
        return AuthRejected(status_code=status_code, code=code, message=message)

    async def request_login_code(
        self,
        *,
        email: str,
        ip: str | None,
        clock: Clock,
        sender: EmailSender,
        limiter: RateLimiter,
        settings: Settings,
    ) -> datetime:
        """Issue a fresh sign-in code, invalidating any previous one."""
        normalized_email = self._users.normalize_email(email)
        limiter.check(key=f"code:email:{normalized_email}", rule=CODE_PER_EMAIL)
        limiter.check(key=f"code:ip:{ip or 'unknown'}", rule=CODE_PER_IP)

        user = await self._users.get_or_create_pending(normalized_email)
        now = clock.now()
        expires_at = now + timedelta(minutes=settings.login_code_ttl_minutes)

        await self._repository.invalidate_pending_tokens(user.id, AuthTokenPurpose.LOGIN_CODE, now)
        code = generate_numeric_code(LOGIN_CODE_LENGTH)
        await self._repository.create_token(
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

    async def request_password_reset_code(
        self,
        *,
        email: str,
        ip: str | None,
        clock: Clock,
        sender: EmailSender,
        limiter: RateLimiter,
        settings: Settings,
    ) -> datetime:
        """Issue a reset code when the account exists; the response never reveals which."""
        normalized_email = self._users.normalize_email(email)
        limiter.check(key=f"reset:email:{normalized_email}", rule=CODE_PER_EMAIL)
        limiter.check(key=f"reset:ip:{ip or 'unknown'}", rule=CODE_PER_IP)

        now = clock.now()
        expires_at = now + timedelta(minutes=settings.login_code_ttl_minutes)
        user = await self._users.get_by_email(normalized_email)
        if user is None or user.status in (UserStatus.BLOCKED, UserStatus.DELETED):
            return expires_at

        await self._repository.invalidate_pending_tokens(
            user.id, AuthTokenPurpose.RESET_PASSWORD, now
        )
        code = generate_numeric_code(LOGIN_CODE_LENGTH)
        await self._repository.create_token(
            user_id=user.id,
            purpose=AuthTokenPurpose.RESET_PASSWORD,
            token_hash=hash_code(code, settings.session_secret),
            expires_at=expires_at,
        )
        try:
            await sender.send(
                password_reset_message(
                    to=user.email,
                    code=code,
                    ttl_minutes=settings.login_code_ttl_minutes,
                    locale=user.locale,
                    name=user.name,
                )
            )
        except Exception:
            # Never reveal delivery problems: the response must stay identical.
            logger.exception("failed to send a password reset code")

        return expires_at

    async def create_session(
        self,
        *,
        email: str,
        clock: Clock,
        limiter: RateLimiter,
        settings: Settings,
        user_agent: str | None,
        ip: str | None,
        code: str | None = None,
        password: str | None = None,
        current_token: str | None = None,
    ) -> SessionResult:
        normalized_email = self._users.normalize_email(email)
        limiter.check(key=f"session:email:{normalized_email}", rule=SESSION_PER_EMAIL)

        now = clock.now()
        if password is not None:
            # Password guessing is the risk; code sign-in is bounded at
            # issuance and by the code space. A per-IP rule on every sign-in
            # would lock out attendees sharing one venue NAT.
            limiter.check(
                key=f"session:password:ip:{ip or 'unknown'}",
                rule=PASSWORD_SESSION_PER_IP,
            )
            user = await self._users.authenticate_with_password(normalized_email, password)
            if user is None:
                return self._rejected(INVALID_CREDENTIALS)
            if user.status in (UserStatus.BLOCKED, UserStatus.DELETED):
                return self._rejected(ACCOUNT_UNAVAILABLE)
            return await self._issue_session(
                user,
                now=now,
                settings=settings,
                user_agent=user_agent,
                ip=ip,
                current_token=current_token,
            )

        user = await self._users.get_by_email(normalized_email)
        if user is None:
            return self._rejected(INVALID_CODE)
        if user.status in (UserStatus.BLOCKED, UserStatus.DELETED):
            return self._rejected(ACCOUNT_UNAVAILABLE)

        token = await self._repository.find_active_token(
            user_id=user.id,
            purpose=AuthTokenPurpose.LOGIN_CODE,
            now=now,
        )
        if token is None:
            return self._rejected(INVALID_CODE)
        if token.attempts >= settings.login_code_max_attempts:
            return self._rejected(TOO_MANY_ATTEMPTS)

        assert code is not None
        if not codes_match(code, token.token_hash, settings.session_secret):
            # The transaction commits this counter, so attempts cannot be reset
            # by simply retrying.
            token.attempts += 1
            await self._session.flush()
            if token.attempts >= settings.login_code_max_attempts:
                return self._rejected(TOO_MANY_ATTEMPTS)
            return self._rejected(INVALID_CODE)

        token.used_at = now
        return await self._issue_session(
            user,
            now=now,
            settings=settings,
            user_agent=user_agent,
            ip=ip,
            current_token=current_token,
        )

    async def _issue_session(
        self,
        user: User,
        *,
        now: datetime,
        settings: Settings,
        user_agent: str | None,
        ip: str | None,
        current_token: str | None,
    ) -> SessionIssued:
        if current_token is not None:
            previous = await self._repository.find_session_by_hash(
                hash_session_token(current_token)
            )
            if previous is not None:
                await self._repository.revoke_session(previous, now)

        await self._users.mark_signed_in(user, now)

        session_token = generate_session_token()
        expires_at = now + timedelta(days=settings.session_ttl_days)
        await self._repository.create_session(
            user_id=user.id,
            token_hash=hash_session_token(session_token),
            expires_at=expires_at,
            user_agent=user_agent,
            ip=ip,
        )
        return SessionIssued(
            user=UserProfileRead.model_validate(user),
            token=session_token,
            expires_at=expires_at,
        )

    async def reset_password(
        self,
        *,
        email: str,
        code: str,
        new_password: str,
        now: datetime,
        settings: Settings,
    ) -> PasswordResetResult:
        """Reset the password, returning a rejection instead of raising.

        Returns `None` on success or an `AuthRejected` (400 invalid code,
        429 too many attempts). The attempt increment is committed by
        returning rather than raising, so a failed attempt cannot be replayed.
        """
        normalized_email = self._users.normalize_email(email)
        user = await self._users.get_by_email(normalized_email)
        if user is None or user.status in (UserStatus.BLOCKED, UserStatus.DELETED):
            return self._rejected(INVALID_CODE)

        token = await self._repository.find_active_token(
            user_id=user.id,
            purpose=AuthTokenPurpose.RESET_PASSWORD,
            now=now,
        )
        if token is None:
            return self._rejected(INVALID_CODE)
        if token.attempts >= settings.login_code_max_attempts:
            return self._rejected(TOO_MANY_ATTEMPTS)

        if not codes_match(code, token.token_hash, settings.session_secret):
            # Return instead of raising: the request transaction must commit
            # this counter, or a failed attempt could be replayed forever.
            token.attempts += 1
            await self._session.flush()
            if token.attempts >= settings.login_code_max_attempts:
                return self._rejected(TOO_MANY_ATTEMPTS)
            return self._rejected(INVALID_CODE)

        await self._repository.invalidate_pending_tokens(
            user.id, AuthTokenPurpose.RESET_PASSWORD, now
        )
        await self._users.reset_password(user.id, new_password)
        await self._repository.revoke_all_sessions(user.id, now)
        return None

    async def resolve_session(self, *, token: str, now: datetime) -> UserRead:
        record = await self._repository.find_active_session(
            token_hash=hash_session_token(token),
            now=now,
        )
        if record is None:
            raise Unauthorized("Session is invalid or expired", code="unauthenticated")

        user = await self._users.get_for_session(record.user_id)
        if user is None:
            raise Unauthorized("Session is invalid or expired", code="unauthenticated")
        return user

    async def revoke_current_session(
        self,
        *,
        token: str,
        now: datetime,
        user_agent: str | None = None,
    ) -> None:
        record = await self._repository.find_session_by_hash(hash_session_token(token))
        if record is None:
            return

        await self._repository.revoke_session(record, now)
        # The device is identified by the agent recorded at sign-in; the header
        # of this request is only a fallback for sessions stored without one.
        agent = record.user_agent or user_agent
        if agent:
            await self._users.revoke_push_subscriptions(
                user_id=record.user_id,
                user_agent=agent,
                now=now,
            )

    async def revoke_all_sessions(self, *, user_id: UUID, now: datetime) -> None:
        await self._repository.revoke_all_sessions(user_id, now)
