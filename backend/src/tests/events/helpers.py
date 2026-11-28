"""Payload helpers shared by the event management tests."""

from typing import Any
from uuid import UUID

from httpx import AsyncClient


def event_payload(**overrides: Any) -> dict[str, Any]:
    values: dict[str, Any] = {
        "title": "Telekom AI Day",
        "description": "Talks and demos",
        "type": "CONFERENCE",
        "visibility": "PRIVATE",
        "startAt": "2026-05-01T09:00:00Z",
        "endAt": "2026-05-01T18:00:00Z",
        "timezone": "Europe/Berlin",
        "defaultLanguage": "EN",
        "registrationRequired": False,
    }
    values.update(overrides)
    return values


async def create_draft(
    client: AsyncClient,
    organizer_id: UUID,
    **overrides: Any,
) -> dict[str, Any]:
    response = await client.post(
        f"/api/v1/organizers/{organizer_id}/events",
        json=event_payload(**overrides),
    )
    assert response.status_code == 201, response.text
    return response.json()


async def publish(client: AsyncClient, event_id: str, **overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {"visibility": "PUBLIC", "status": "PUBLISHED"}
    payload.update(overrides)
    response = await client.patch(f"/api/v1/events/{event_id}", json=payload)
    assert response.status_code == 200, response.text
    return response.json()
