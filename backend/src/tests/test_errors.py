from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel

from app.core.errors import Conflict
from app.main import create_app


class Payload(BaseModel):
    title: str


def build_client() -> TestClient:
    app: FastAPI = create_app()

    @app.get("/_test/conflict")
    async def raise_conflict() -> None:
        raise Conflict("already exists")

    @app.post("/_test/validate")
    async def validate(payload: Payload) -> dict[str, str]:
        return {"title": payload.title}

    @app.get("/_test/crash")
    async def crash() -> None:
        raise RuntimeError("boom")

    return TestClient(app, raise_server_exceptions=False)


def test_not_found_envelope() -> None:
    with build_client() as client:
        response = client.get("/_test/missing")

    assert response.status_code == 404
    assert response.json() == {"error": {"code": "not_found", "message": "Not Found"}}


def test_conflict_envelope() -> None:
    with build_client() as client:
        response = client.get("/_test/conflict")

    assert response.status_code == 409
    assert response.json() == {"error": {"code": "conflict", "message": "already exists"}}


def test_validation_envelope() -> None:
    with build_client() as client:
        response = client.post("/_test/validate", json={})

    assert response.status_code == 422
    body = response.json()
    assert body["error"]["code"] == "validation_error"
    assert "title" in body["error"]["message"]


def test_internal_error_hides_details() -> None:
    with build_client() as client:
        response = client.get("/_test/crash")

    assert response.status_code == 500
    assert response.json() == {
        "error": {"code": "internal_error", "message": "Internal server error"}
    }
    assert "boom" not in response.text
