"""Shared setup for calendar tests."""

from datetime import timedelta
from urllib.parse import parse_qs, urlparse

from httpx import AsyncClient, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.calendars.enums import CalendarProviderName
from app.calendars.models import CalendarConnection
from app.calendars.providers import CalendarProviders
from app.calendars.repository import CalendarRepository
from app.calendars.service import (
    CalendarService,
    generate_code_verifier,
    generate_state,
    hash_state,
)
from app.core.clock import Clock
from app.core.config import Settings
from app.core.token_cipher import get_token_cipher
from app.users.models import User
from tests.utils import assert_response, sign_in


async def start_oauth(
    client: AsyncClient,
    *,
    provider: CalendarProviderName,
) -> str:
    response = await client.post(
        "/api/v1/users/me/calendar-connections",
        json={"provider": provider.value},
    )
    assert_response(response, 201)
    return str(response.json()["authorizationUrl"])


def state_from_url(url: str) -> str:
    return parse_qs(urlparse(url).query)["state"][0]


async def connect_through_callback(
    client: AsyncClient,
    db_session: AsyncSession,
    user: User,
    *,
    provider: CalendarProviderName,
) -> Response:
    await sign_in(client, db_session, user)
    url = await start_oauth(client, provider=provider)
    return await client.get(
        f"/api/v1/calendar-connections/callback/{provider.value.lower()}",
        params={"code": "authorization-code", "state": state_from_url(url)},
    )


async def connect_directly(
    db_session: AsyncSession,
    user: User,
    *,
    provider: CalendarProviderName,
    providers: CalendarProviders,
    clock: Clock,
    settings: Settings,
) -> CalendarConnection:
    """Create a connection without HTTP, for sync-service tests."""
    now = clock.now()
    cipher = get_token_cipher(settings)
    service = CalendarService(db_session)
    repository = CalendarRepository(db_session)
    state = generate_state()
    await repository.create_oauth_state(
        user_id=user.id,
        provider=provider,
        state_hash=hash_state(state),
        code_verifier_enc=cipher.encrypt(generate_code_verifier()),
        expires_at=now + timedelta(minutes=10),
    )
    return await service.complete_connection(
        provider_name=provider,
        state=state,
        code="authorization-code",
        clock=clock,
        settings=settings,
        providers=providers,
    )
