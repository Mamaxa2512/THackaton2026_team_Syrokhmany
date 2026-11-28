from datetime import datetime

from httpx import AsyncClient, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.constants import SESSION_COOKIE_NAME
from app.users.models import User
from tests.factories import DEFAULT_SESSION_TOKEN, create_auth_session


def assert_response(response: Response, status_code: int) -> None:
    """Assert the status and show the body when it does not match."""
    assert response.status_code == status_code, (
        f"expected HTTP {status_code}, got {response.status_code}: {response.text}"
    )


async def sign_in(
    client: AsyncClient,
    session: AsyncSession,
    user: User,
    *,
    token: str = DEFAULT_SESSION_TOKEN,
    now: datetime | None = None,
) -> None:
    """Create a cookie session directly; the sign-in flow is tested separately."""
    await create_auth_session(session, user, token=token, now=now)
    client.cookies.set(SESSION_COOKIE_NAME, token)
