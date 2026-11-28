from datetime import UTC, datetime, timedelta

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.agenda.enums import AgendaItemType, SessionFormat, SessionStatus, SpeakerRole
from app.core.enums import Language
from app.events.enums import EventStatus, EventVisibility
from tests.factories import (
    EVENT_START,
    attach_speaker,
    create_agenda_item,
    create_event,
    create_perk,
    create_room,
    create_session,
    create_speaker,
    create_track,
    create_venue,
)
from tests.utils import assert_response


async def test_unlisted_event_is_reachable_by_slug(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    event = await create_event(
        db_session,
        slug="secret-meetup",
        visibility=EventVisibility.UNLISTED,
    )

    response = await client.get(f"/api/v1/events/{event.slug}")

    assert_response(response, 200)
    assert response.json()["slug"] == event.slug


async def test_draft_private_and_cancelled_events_return_404(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await create_event(db_session, slug="draft", status=EventStatus.DRAFT)
    await create_event(db_session, slug="private", visibility=EventVisibility.PRIVATE)
    await create_event(db_session, slug="cancelled", status=EventStatus.CANCELLED)

    for slug in ("draft", "private", "cancelled"):
        response = await client.get(f"/api/v1/events/{slug}")

        assert_response(response, 404)
        assert response.json()["error"]["code"] == "not_found"


async def test_unknown_slug_returns_404(client: AsyncClient) -> None:
    response = await client.get("/api/v1/events/does-not-exist")

    assert_response(response, 404)
    assert response.json()["error"]["code"] == "not_found"


async def test_event_detail_orders_agenda_by_time_then_order(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    event = await create_event(db_session, slug="ordered")
    await create_agenda_item(
        db_session,
        event,
        title="Late, first in order",
        start_at=EVENT_START + timedelta(hours=2),
        order=1,
    )
    await create_agenda_item(
        db_session,
        event,
        title="Early",
        start_at=EVENT_START + timedelta(hours=1),
        order=5,
    )
    await create_agenda_item(
        db_session,
        event,
        title="Late, second in order",
        start_at=EVENT_START + timedelta(hours=2),
        order=2,
    )

    response = await client.get(f"/api/v1/events/{event.slug}")

    assert_response(response, 200)
    agenda = response.json()["agenda"]
    assert [item["title"] for item in agenda] == [
        "Early",
        "Late, first in order",
        "Late, second in order",
    ]
    assert agenda[0]["timeSlot"]["startAt"].startswith("2026-05-01T10:00:00")
    assert agenda[0]["timeSlot"]["timezone"] == event.timezone


async def test_event_detail_returns_active_perks_in_position_order(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    event = await create_event(db_session, slug="perks")
    await create_perk(
        db_session,
        event,
        name="Later same position",
        position=1,
        created_at=datetime(2026, 1, 2, tzinfo=UTC),
    )
    await create_perk(
        db_session,
        event,
        name="Earlier same position",
        position=1,
        created_at=datetime(2026, 1, 1, tzinfo=UTC),
    )
    await create_perk(db_session, event, name="Last", position=2)
    await create_perk(db_session, event, name="Inactive", position=0, is_active=False)

    response = await client.get(f"/api/v1/events/{event.slug}")

    assert_response(response, 200)
    perks = response.json()["perks"]
    assert [perk["name"] for perk in perks] == [
        "Earlier same position",
        "Later same position",
        "Last",
    ]
    assert perks[0]["isActive"] is True


async def test_event_detail_returns_session_details_and_speakers(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    venue = await create_venue(db_session)
    room = await create_room(db_session, venue, name="Auditorium")
    event = await create_event(db_session, slug="sessions", venue=venue)
    track = await create_track(db_session, event, name="AI")
    speaker = await create_speaker(db_session, name="Grace Hopper")
    item = await create_agenda_item(
        db_session,
        event,
        title="Opening talk",
        type=AgendaItemType.SESSION,
    )
    session = await create_session(
        db_session,
        item,
        room=room,
        track=track,
        description="Welcome to the event",
        format=SessionFormat.WORKSHOP,
        status=SessionStatus.SCHEDULED,
        language=Language.SK,
        online_url="https://example.com/live",
    )
    await attach_speaker(db_session, session, speaker, role=SpeakerRole.MODERATOR)

    draft_item = await create_agenda_item(
        db_session,
        event,
        title="Unpublished talk",
        type=AgendaItemType.SESSION,
        start_at=EVENT_START + timedelta(hours=3),
    )
    await create_session(db_session, draft_item, status=SessionStatus.DRAFT)

    response = await client.get(f"/api/v1/events/{event.slug}")

    assert_response(response, 200)
    body = response.json()
    assert [entry["title"] for entry in body["agenda"]] == ["Opening talk"]
    entry = body["agenda"][0]
    assert entry["description"] == "Welcome to the event"
    assert entry["format"] == "WORKSHOP"
    assert entry["status"] == "SCHEDULED"
    assert entry["language"] == "SK"
    assert entry["onlineUrl"] == "https://example.com/live"
    assert entry["room"]["name"] == "Auditorium"
    assert entry["track"]["name"] == "AI"
    assert entry["speakers"] == [
        {
            "speaker": {
                "id": str(speaker.id),
                "name": "Grace Hopper",
                "bio": None,
                "company": "Telekom",
                "links": None,
            },
            "role": "MODERATOR",
        }
    ]


async def test_event_detail_includes_venue(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    venue = await create_venue(db_session, name="Telekom Dome")
    event = await create_event(db_session, slug="with-venue", venue=venue)

    response = await client.get(f"/api/v1/events/{event.slug}")

    assert_response(response, 200)
    body = response.json()
    assert body["venue"]["name"] == "Telekom Dome"
    assert body["venue"]["address"] == "Friedrich-Ebert-Allee 140, Bonn"
    assert body["description"] == "A test event"
    assert body["organizer"]["id"] == str(event.organizer_id)
    assert body["organizer"]["name"] == "Telekom Events"
