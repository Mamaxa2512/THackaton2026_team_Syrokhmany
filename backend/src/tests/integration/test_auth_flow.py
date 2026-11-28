from httpx import AsyncClient

from tests.auth.helpers import sign_in
from tests.support import FakeEmailSender
from tests.utils import assert_response


async def test_request_code_sign_in_and_read_the_current_user(
    client: AsyncClient,
    email_sender: FakeEmailSender,
) -> None:
    signed_in = await sign_in(client, email_sender)

    assert_response(signed_in, 201)
    user = signed_in.json()["user"]
    assert user["status"] == "ACTIVE"
    assert user["emailVerifiedAt"] is not None

    me = await client.get("/api/v1/users/me")

    assert_response(me, 200)
    assert me.json()["id"] == user["id"]
    assert me.json()["email"] == user["email"]
