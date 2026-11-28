"""Shared steps for auth tests."""

from httpx import AsyncClient, Response

from tests.support import FakeEmailSender
from tests.utils import assert_response

EMAIL = "attendee@example.com"


async def request_code(
    client: AsyncClient,
    email_sender: FakeEmailSender,
    *,
    email: str = EMAIL,
) -> str:
    response = await client.post("/api/v1/auth/verification-codes", json={"email": email})
    assert_response(response, 202)
    return email_sender.last_code()


async def sign_in(
    client: AsyncClient,
    email_sender: FakeEmailSender,
    *,
    email: str = EMAIL,
) -> Response:
    code = await request_code(client, email_sender, email=email)
    return await client.post("/api/v1/auth/sessions", json={"email": email, "code": code})
