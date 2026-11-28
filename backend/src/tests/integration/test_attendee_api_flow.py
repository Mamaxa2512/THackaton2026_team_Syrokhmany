"""The real HTTP contract used by the attendee frontend, without mock API data."""

from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from tests.auth.helpers import sign_in
from tests.factories import create_agenda_item, create_event
from tests.support import FakeEmailSender, FrozenClock
from tests.utils import assert_response


@pytest.fixture
def clock() -> FrozenClock:
    return FrozenClock(datetime(2026, 1, 1, 12, tzinfo=UTC))


async def test_public_catalog_email_sign_in_registration_and_personal_plan(
    client: AsyncClient,
    db_session: AsyncSession,
    email_sender: FakeEmailSender,
) -> None:
    event = await create_event(db_session)
    first = await create_agenda_item(db_session, event, title="Opening keynote")
    overlapping = await create_agenda_item(
        db_session,
        event,
        title="Parallel session",
        start_at=event.start_at + timedelta(minutes=15),
        end_at=event.start_at + timedelta(minutes=45),
    )

    catalog = await client.get("/api/v1/events")
    assert_response(catalog, 200)
    assert catalog.json()["items"][0]["slug"] == event.slug
    public_detail = await client.get(f"/api/v1/events/{event.slug}")
    assert_response(public_detail, 200)
    assert public_detail.json()["id"] == str(event.id)
    assert {item["id"] for item in public_detail.json()["agenda"]} == {
        str(first.id),
        str(overlapping.id),
    }

    signed_in = await sign_in(client, email_sender, email="integration.attendee@example.com")
    assert_response(signed_in, 201)
    me = await client.get("/api/v1/users/me")
    assert_response(me, 200)
    assert me.json()["id"] == signed_in.json()["user"]["id"]

    registration_url = f"/api/v1/events/{event.id}/registrations/me"
    registration = await client.put(registration_url)
    assert_response(registration, 201)
    repeated = await client.put(registration_url)
    assert_response(repeated, 200)
    assert repeated.json()["id"] == registration.json()["id"]

    registrations = await client.get("/api/v1/users/me/registrations")
    assert_response(registrations, 200)
    assert registrations.json()["items"][0]["event"]["slug"] == event.slug

    first_url = f"/api/v1/users/me/agenda-selections/{first.id}"
    second_url = f"/api/v1/users/me/agenda-selections/{overlapping.id}"
    assert_response(await client.put(first_url), 201)
    second = await client.put(second_url)
    assert_response(second, 201)
    assert second.json()["conflicts"][0]["agendaItemId"] == str(first.id)

    plan_url = f"/api/v1/users/me/agenda-selections?eventId={event.id}"
    plan = await client.get(plan_url)
    assert_response(plan, 200)
    entries = plan.json()["days"][0]["items"]
    assert {entry["agendaItemId"] for entry in entries} == {str(first.id), str(overlapping.id)}

    assert_response(await client.delete(second_url), 204)
    refreshed = await client.get(plan_url)
    assert_response(refreshed, 200)
    remaining = refreshed.json()["days"][0]["items"]
    assert [entry["agendaItemId"] for entry in remaining] == [str(first.id)]
    assert remaining[0]["conflicts"] == []

    assert_response(await client.delete("/api/v1/auth/sessions/current"), 204)
    assert_response(await client.get("/api/v1/users/me"), 401)
    assert_response(await client.get(plan_url), 401)
    assert_response(await client.get(f"/api/v1/events/{event.slug}"), 200)
