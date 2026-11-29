"""Creating speakers for the agenda builder (global speaker catalog)."""

from uuid import UUID

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.agenda.models import Speaker
from app.users.models import UserStatus
from tests.helpers import login
from tests.support import FrozenClock
from tests.utils import assert_response


async def test_active_user_creates_a_speaker(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    await login(client, db_session, clock)

    response = await client.post(
        "/api/v1/speakers",
        json={
            "name": "Ada Lovelace",
            "bio": "Mathematician and first programmer",
            "company": "Telekom",
            "links": {"linkedin": "https://example.com/ada"},
        },
    )

    assert_response(response, 201)
    body = response.json()
    assert set(body) == {"id", "name", "bio", "company", "links"}
    assert body["name"] == "Ada Lovelace"
    assert body["company"] == "Telekom"
    assert body["links"] == {"linkedin": "https://example.com/ada"}

    speaker = await db_session.get(Speaker, UUID(body["id"]))
    assert speaker is not None
    assert speaker.name == "Ada Lovelace"


async def test_speaker_optional_fields_default_to_null(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    await login(client, db_session, clock)

    response = await client.post("/api/v1/speakers", json={"name": "Grace Hopper"})

    assert_response(response, 201)
    body = response.json()
    assert body["bio"] is None
    assert body["company"] is None
    assert body["links"] is None


async def test_blank_speaker_name_returns_422(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    await login(client, db_session, clock)

    response = await client.post("/api/v1/speakers", json={"name": "   "})

    assert_response(response, 422)


async def test_create_speaker_requires_auth(client: AsyncClient) -> None:
    response = await client.post("/api/v1/speakers", json={"name": "Ada Lovelace"})

    assert_response(response, 401)


async def test_pending_user_cannot_create_speaker(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    await login(client, db_session, clock, status=UserStatus.PENDING)

    response = await client.post("/api/v1/speakers", json={"name": "Ada Lovelace"})

    assert_response(response, 403)
    assert response.json()["error"]["code"] == "inactive_user"
