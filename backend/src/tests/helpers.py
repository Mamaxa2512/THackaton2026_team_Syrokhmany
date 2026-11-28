"""Shared steps for tests that need a signed-in user or a team."""

from uuid import UUID, uuid4

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.constants import SESSION_COOKIE_NAME
from app.organizers.enums import OrganizerRole
from app.organizers.models import Organizer
from app.users.models import User, UserStatus
from tests import factories
from tests.support import FrozenClock


async def authenticate(
    client: AsyncClient,
    session: AsyncSession,
    clock: FrozenClock,
    user: User,
) -> None:
    """Create a session for an existing user and put it in the client cookie jar."""
    token = uuid4().hex
    await factories.create_auth_session(session, user, token=token, now=clock.now())
    client.cookies.set(SESSION_COOKIE_NAME, token)


async def login(
    client: AsyncClient,
    session: AsyncSession,
    clock: FrozenClock,
    *,
    email: str | None = None,
    status: UserStatus = UserStatus.ACTIVE,
) -> User:
    user = await factories.create_user(
        session,
        email=email or f"user-{uuid4().hex[:8]}@example.com",
        status=status,
    )
    await authenticate(client, session, clock, user)
    return user


async def add_member(
    session: AsyncSession,
    organizer_id: UUID,
    user: User,
    role: OrganizerRole = OrganizerRole.MEMBER,
) -> Organizer:
    organizer = await session.get(Organizer, organizer_id)
    assert organizer is not None
    await factories.create_membership(session, organizer, user, role=role)
    return organizer


async def create_team(client: AsyncClient, *, name: str = "Telekom Events") -> UUID:
    response = await client.post(
        "/api/v1/organizers",
        json={"name": name, "slug": f"team-{uuid4().hex[:8]}"},
    )
    assert response.status_code == 201, response.text
    return UUID(response.json()["id"])
