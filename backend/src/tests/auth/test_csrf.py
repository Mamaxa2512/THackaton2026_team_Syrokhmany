from httpx import AsyncClient

from tests.auth.helpers import EMAIL
from tests.support import FakeEmailSender
from tests.utils import assert_response


async def test_a_foreign_origin_is_rejected(
    client: AsyncClient,
    email_sender: FakeEmailSender,
) -> None:
    response = await client.post(
        "/api/v1/auth/verification-codes",
        json={"email": EMAIL},
        headers={"origin": "https://evil.example"},
    )

    assert_response(response, 403)
    assert response.json()["error"]["code"] == "forbidden"
    assert email_sender.messages == []


async def test_an_allowed_origin_passes_and_gets_cors_headers(
    client: AsyncClient,
) -> None:
    response = await client.post(
        "/api/v1/auth/verification-codes",
        json={"email": EMAIL},
        headers={"origin": "http://localhost:5173"},
    )

    assert_response(response, 202)
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"
    assert response.headers["access-control-allow-credentials"] == "true"


async def test_a_request_without_an_origin_is_allowed(client: AsyncClient) -> None:
    response = await client.post("/api/v1/auth/verification-codes", json={"email": EMAIL})

    assert_response(response, 202)


async def test_an_unsafe_method_from_a_foreign_origin_is_rejected(
    client: AsyncClient,
) -> None:
    response = await client.delete(
        "/api/v1/auth/sessions/current",
        headers={"origin": "https://evil.example"},
    )

    assert_response(response, 403)
    assert response.json()["error"]["code"] == "forbidden"


async def test_safe_methods_ignore_the_origin(client: AsyncClient) -> None:
    response = await client.get("/api/v1/users/me", headers={"origin": "https://evil.example"})

    assert_response(response, 401)
    assert response.json()["error"]["code"] == "unauthenticated"
