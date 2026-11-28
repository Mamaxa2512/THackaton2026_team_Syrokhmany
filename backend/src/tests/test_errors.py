from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from pydantic import BaseModel

from app.core.errors import Conflict
from app.main import create_app


class Payload(BaseModel):
    title: str


def build_app() -> FastAPI:
    app = create_app()

    @app.get("/_test/conflict")
    async def raise_conflict() -> None:
        raise Conflict("already exists")

    @app.post("/_test/validate")
    async def validate(payload: Payload) -> dict[str, str]:
        return {"title": payload.title}

    @app.get("/_test/crash")
    async def crash() -> None:
        raise RuntimeError("boom")

    return app


def build_client() -> AsyncClient:
    transport = ASGITransport(app=build_app(), raise_app_exceptions=False)
    return AsyncClient(transport=transport, base_url="http://test")


async def test_not_found_envelope() -> None:
    async with build_client() as client:
        response = await client.get("/_test/missing")

    assert response.status_code == 404
    assert response.json() == {"error": {"code": "not_found", "message": "Not Found"}}


async def test_conflict_envelope() -> None:
    async with build_client() as client:
        response = await client.get("/_test/conflict")

    assert response.status_code == 409
    assert response.json() == {"error": {"code": "conflict", "message": "already exists"}}


async def test_validation_envelope() -> None:
    async with build_client() as client:
        response = await client.post("/_test/validate", json={})

    assert response.status_code == 422
    body = response.json()
    assert body["error"]["code"] == "validation_error"
    assert "title" in body["error"]["message"]


async def test_internal_error_hides_details() -> None:
    async with build_client() as client:
        response = await client.get("/_test/crash")

    assert response.status_code == 500
    assert response.json() == {
        "error": {"code": "internal_error", "message": "Internal server error"}
    }
    assert "boom" not in response.text
