"""Use cases for connecting, managing and disconnecting calendars."""

import base64
import hashlib
import logging
import secrets
from datetime import datetime, timedelta
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.calendars.enums import (
    CalendarConnectionStatus,
    CalendarProviderName,
)
from app.calendars.exceptions import (
    CalendarConnectionNotActive,
    CalendarConnectionNotFound,
    InvalidOAuthState,
)
from app.calendars.models import CalendarConnection, CalendarSyncJob
from app.calendars.providers import CalendarProvider, CalendarProviders
from app.calendars.providers.base import OAuthCredentials
from app.calendars.repository import CalendarRepository
from app.calendars.schemas import CalendarConnectionRead
from app.core.clock import Clock
from app.core.config import Settings
from app.core.ratelimit import (
    CALENDAR_OAUTH_PER_IP,
    CALENDAR_OAUTH_PER_USER,
    RateLimiter,
)
from app.core.token_cipher import TokenCipher, get_token_cipher
from app.users.service import UserService

logger = logging.getLogger(__name__)

STATE_BYTES = 32
VERIFIER_BYTES = 64


def hash_state(state: str) -> str:
    return hashlib.sha256(state.encode()).hexdigest()


def generate_state() -> str:
    return secrets.token_urlsafe(STATE_BYTES)


def generate_code_verifier() -> str:
    return secrets.token_urlsafe(VERIFIER_BYTES)


def code_challenge(verifier: str) -> str:
    digest = hashlib.sha256(verifier.encode()).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode()


class CalendarService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._repository = CalendarRepository(session)
        self._users = UserService(session)

    @staticmethod
    def _to_read(
        connection: CalendarConnection,
        *,
        missing_event_count: int = 0,
    ) -> CalendarConnectionRead:
        return CalendarConnectionRead(
            id=connection.id,
            provider=connection.provider,
            account=connection.provider_account_id,
            status=connection.status,
            sync_enabled=connection.sync_enabled,
            last_synced_at=connection.last_synced_at,
            created_at=connection.created_at,
            missing_event_count=missing_event_count,
        )

    async def start_connection(
        self,
        *,
        user_id: UUID,
        provider_name: CalendarProviderName,
        clock: Clock,
        settings: Settings,
        providers: CalendarProviders,
        limiter: RateLimiter,
        ip: str | None,
    ) -> str:
        limiter.check(key=f"calendar:start:user:{user_id}", rule=CALENDAR_OAUTH_PER_USER)
        limiter.check(
            key=f"calendar:start:ip:{ip or 'unknown'}",
            rule=CALENDAR_OAUTH_PER_IP,
        )

        provider = providers.get(provider_name)
        cipher = get_token_cipher(settings)
        now = clock.now()
        await self._repository.delete_expired_oauth_states(now)

        state = generate_state()
        verifier = generate_code_verifier()
        await self._repository.create_oauth_state(
            user_id=user_id,
            provider=provider_name,
            state_hash=hash_state(state),
            code_verifier_enc=cipher.encrypt(verifier),
            expires_at=now + timedelta(minutes=settings.calendar_oauth_state_ttl_minutes),
        )
        return provider.authorization_url(
            state=state,
            code_challenge=code_challenge(verifier),
        )

    async def complete_connection(
        self,
        *,
        provider_name: CalendarProviderName,
        state: str,
        code: str,
        clock: Clock,
        settings: Settings,
        providers: CalendarProviders,
        expected_user_id: UUID | None = None,
    ) -> CalendarConnection:
        now = clock.now()
        record = await self._repository.get_oauth_state_for_update(hash_state(state))
        if (
            record is None
            or record.provider != provider_name
            or record.consumed_at is not None
            or record.expires_at <= now
            or (expected_user_id is not None and record.user_id != expected_user_id)
        ):
            raise InvalidOAuthState("The sign-in request is invalid or expired")

        # Consume before the network call so a replay cannot race this request.
        record.consumed_at = now

        provider = providers.get(provider_name)
        cipher = get_token_cipher(settings)
        verifier = cipher.decrypt(record.code_verifier_enc)
        credentials = await provider.exchange_code(code=code, code_verifier=verifier)

        account = credentials.account
        if not account:
            account = (await self._users.get_user(record.user_id)).email
        account = account.strip().lower()

        connection = await self._repository.get_by_account(
            user_id=record.user_id,
            provider=provider_name,
            provider_account_id=account,
        )
        if connection is None:
            connection = await self._repository.create_connection(
                user_id=record.user_id,
                provider=provider_name,
                provider_account_id=account,
                status=CalendarConnectionStatus.ACTIVE,
                sync_enabled=True,
            )
        else:
            connection.status = CalendarConnectionStatus.ACTIVE
            connection.sync_enabled = True
            connection.revoked_at = None

        self._store_credentials(connection, credentials, cipher=cipher, now=now)
        await self._enqueue_for_connection(connection, now=now)
        return connection

    async def list_connections(self, user_id: UUID) -> list[CalendarConnectionRead]:
        connections = await self._repository.list_connections(user_id)
        missing = await self._repository.count_missing_links(
            [connection.id for connection in connections]
        )
        return [
            self._to_read(
                connection,
                missing_event_count=missing.get(connection.id, 0),
            )
            for connection in connections
        ]

    async def set_sync_enabled(
        self,
        *,
        user_id: UUID,
        connection_id: UUID,
        sync_enabled: bool,
        now: datetime,
    ) -> CalendarConnectionRead:
        connection = await self._repository.get_owned_connection_for_update(
            connection_id=connection_id,
            user_id=user_id,
        )
        if connection is None:
            raise CalendarConnectionNotFound("Calendar connection not found")
        if connection.status == CalendarConnectionStatus.REVOKED:
            raise CalendarConnectionNotActive("This calendar connection is disconnected")

        connection.sync_enabled = sync_enabled
        if sync_enabled:
            await self._enqueue_for_connection(connection, now=now)
        missing = await self._repository.count_missing_links([connection.id])
        return self._to_read(
            connection,
            missing_event_count=missing.get(connection.id, 0),
        )

    async def disconnect(
        self,
        *,
        user_id: UUID,
        connection_id: UUID,
        delete_calendar: bool,
        now: datetime,
        settings: Settings,
        providers: CalendarProviders,
    ) -> None:
        connection = await self._repository.get_owned_connection_for_update(
            connection_id=connection_id,
            user_id=user_id,
        )
        if connection is None:
            raise CalendarConnectionNotFound("Calendar connection not found")
        if connection.status == CalendarConnectionStatus.REVOKED:
            return

        cipher = get_token_cipher(settings)
        await self._revoke_remote_tokens(
            connection,
            cipher=cipher,
            providers=providers,
            delete_calendar=delete_calendar,
            now=now,
        )

        connection.status = CalendarConnectionStatus.REVOKED
        connection.revoked_at = now
        connection.sync_enabled = False
        connection.access_token_enc = None
        connection.refresh_token_enc = None
        connection.expires_at = None
        if delete_calendar:
            # A reconnect must create a fresh calendar instead of writing into
            # the one the user just asked us to delete.
            connection.external_calendar_id = None
        await self._repository.delete_links(connection.id)
        await self._repository.delete_pending_jobs(connection.id)

    async def enqueue_sync(
        self,
        *,
        user_id: UUID,
        connection_id: UUID,
        now: datetime,
    ) -> CalendarSyncJob:
        connection = await self._repository.get_owned_connection(
            connection_id=connection_id,
            user_id=user_id,
        )
        if connection is None:
            raise CalendarConnectionNotFound("Calendar connection not found")
        if connection.status != CalendarConnectionStatus.ACTIVE or not connection.sync_enabled:
            raise CalendarConnectionNotActive("Calendar sync is not active")

        existing = await self._repository.find_active_job(connection.id)
        if existing is not None:
            return existing
        return await self._repository.create_job(connection_id=connection.id, run_after=now)

    async def _enqueue_for_connection(
        self,
        connection: CalendarConnection,
        *,
        now: datetime,
    ) -> CalendarSyncJob | None:
        if await self._repository.find_active_job(connection.id) is not None:
            return None
        return await self._repository.create_job(connection_id=connection.id, run_after=now)

    @staticmethod
    def _store_credentials(
        connection: CalendarConnection,
        credentials: OAuthCredentials,
        *,
        cipher: TokenCipher,
        now: datetime,
    ) -> None:
        connection.access_token_enc = cipher.encrypt(credentials.access_token)
        if credentials.refresh_token:
            connection.refresh_token_enc = cipher.encrypt(credentials.refresh_token)
        connection.expires_at = (
            now + timedelta(seconds=credentials.expires_in)
            if credentials.expires_in is not None
            else None
        )
        connection.scopes = list(credentials.scopes)

    async def _revoke_remote_tokens(
        self,
        connection: CalendarConnection,
        *,
        cipher: TokenCipher,
        providers: CalendarProviders,
        delete_calendar: bool,
        now: datetime,
    ) -> None:
        if not providers.configured(connection.provider):
            return
        provider = providers.get(connection.provider)

        access_token = self._decrypt_optional(
            cipher,
            connection.access_token_enc,
            connection_id=connection.id,
        )
        refresh_token = self._decrypt_optional(
            cipher,
            connection.refresh_token_enc,
            connection_id=connection.id,
        )

        # Delete the calendar before revoking, because revoking the grant
        # invalidates the access token needed for the DELETE call.
        if delete_calendar and connection.external_calendar_id:
            token = await self._disconnect_access_token(
                connection,
                access_token=access_token,
                refresh_token=refresh_token,
                provider=provider,
                now=now,
            )
            if token is not None:
                try:
                    await provider.delete_calendar(
                        access_token=token,
                        calendar_id=connection.external_calendar_id,
                    )
                except Exception:
                    logger.warning(
                        "external calendar deletion failed",
                        extra={"connection_id": str(connection.id)},
                    )

        token_to_revoke = refresh_token or access_token
        if token_to_revoke is not None:
            try:
                await provider.revoke(token=token_to_revoke)
            except Exception:
                # Disconnect must always succeed locally.
                logger.warning(
                    "calendar token revocation failed",
                    extra={"connection_id": str(connection.id)},
                )

    @staticmethod
    def _decrypt_optional(
        cipher: TokenCipher,
        value: str | None,
        *,
        connection_id: UUID,
    ) -> str | None:
        if value is None:
            return None
        try:
            return cipher.decrypt(value)
        except Exception:
            logger.warning(
                "stored calendar token could not be decrypted",
                extra={"connection_id": str(connection_id)},
            )
            return None

    async def _disconnect_access_token(
        self,
        connection: CalendarConnection,
        *,
        access_token: str | None,
        refresh_token: str | None,
        provider: CalendarProvider,
        now: datetime,
    ) -> str | None:
        if access_token is not None and (
            connection.expires_at is None or connection.expires_at > now
        ):
            return access_token
        if refresh_token is None:
            return access_token
        try:
            credentials = await provider.refresh(refresh_token=refresh_token)
        except Exception:
            return access_token
        return credentials.access_token
