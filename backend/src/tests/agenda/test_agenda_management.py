"""Management of an event's agenda: items, sessions and speakers."""

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

from httpx import AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agenda.enums import AgendaItemType, SessionFormat, SessionStatus
from app.agenda.models import AgendaItem, Session, SessionSpeaker, Speaker, TimeSlot
from app.events.enums import EventStatus
from app.events.models import Event, Venue
from app.organizers.enums import EventRole, OrganizerRole
from app.organizers.models import Organizer
from app.users.models import User, UserStatus
from tests import factories
from tests.helpers import add_member, create_team, login
from tests.support import FrozenClock
from tests.utils import assert_response

START = datetime(2026, 5, 1, 9, 0, tzinfo=UTC)


def item_payload(**overrides: Any) -> dict[str, Any]:
    values: dict[str, Any] = {
        "title": "Opening keynote",
        "type": "MAIN_PROGRAM",
        "order": 0,
        "timeSlot": {
            "startAt": "2026-05-01T09:00:00Z",
            "endAt": "2026-05-01T10:00:00Z",
        },
    }
    values.update(overrides)
    return values


async def create_managed_event(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
    *,
    venue: Venue | None = None,
    **overrides: Any,
) -> tuple[User, Event]:
    user = await login(client, db_session, clock)
    organizer = await factories.create_organizer(db_session)
    await factories.create_membership(db_session, organizer, user, role=OrganizerRole.OWNER)
    event = await factories.create_event(
        db_session,
        organizer=organizer,
        created_by=user,
        venue=venue,
        **overrides,
    )
    return user, event


async def create_session_item(
    db_session: AsyncSession,
    event: Event,
    *,
    start_at: datetime = START,
    **overrides: Any,
) -> tuple[AgendaItem, Session]:
    item = await factories.create_agenda_item(
        db_session,
        event,
        title="Deep dive",
        type=AgendaItemType.SESSION,
        start_at=start_at,
        **overrides,
    )
    session = await factories.create_session(db_session, item)
    return item, session


async def test_owner_cruds_agenda_item(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    _, event = await create_managed_event(client, db_session, clock)

    created = await client.post(
        f"/api/v1/events/{event.id}/agenda-items",
        json=item_payload(),
    )

    assert_response(created, 201)
    body = created.json()
    assert body["title"] == "Opening keynote"
    assert body["type"] == "MAIN_PROGRAM"
    assert body["order"] == 0
    assert body["timeSlot"]["timezone"] == event.timezone
    assert body["timeSlot"]["startAt"].startswith("2026-05-01T09:00:00")
    assert body["description"] is None
    assert body["format"] is None
    assert body["status"] is None
    assert body["language"] is None
    assert body["room"] is None
    assert body["track"] is None
    assert body["speakers"] == []
    assert created.headers["location"] == (f"/api/v1/events/{event.id}/agenda-items/{body['id']}")

    item_id = body["id"]
    fetched = await client.get(f"/api/v1/events/{event.id}/agenda-items/{item_id}")
    assert_response(fetched, 200)
    assert fetched.json()["title"] == "Opening keynote"

    updated = await client.patch(
        f"/api/v1/events/{event.id}/agenda-items/{item_id}",
        json={"title": "Updated keynote", "order": 3},
    )
    assert_response(updated, 200)
    assert updated.json()["title"] == "Updated keynote"
    assert updated.json()["order"] == 3
    assert updated.json()["type"] == "MAIN_PROGRAM"

    deleted = await client.delete(f"/api/v1/events/{event.id}/agenda-items/{item_id}")
    assert_response(deleted, 204)

    missing = await client.get(f"/api/v1/events/{event.id}/agenda-items/{item_id}")
    assert_response(missing, 404)
    assert missing.json()["error"]["code"] == "agenda_item_not_found"


async def test_manager_can_manage_the_agenda(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    _, event = await create_managed_event(client, db_session, clock)
    manager = await login(client, db_session, clock)
    await add_member(db_session, event.organizer_id, manager, role=OrganizerRole.MANAGER)

    created = await client.post(
        f"/api/v1/events/{event.id}/agenda-items",
        json=item_payload(),
    )
    assert_response(created, 201)
    item_id = created.json()["id"]

    listed = await client.get(f"/api/v1/events/{event.id}/agenda-items")
    assert_response(listed, 200)
    assert listed.json()["total"] == 1

    updated = await client.patch(
        f"/api/v1/events/{event.id}/agenda-items/{item_id}",
        json={"order": 1},
    )
    assert_response(updated, 200)

    deleted = await client.delete(f"/api/v1/events/{event.id}/agenda-items/{item_id}")
    assert_response(deleted, 204)


async def test_member_and_foreign_team_and_event_staff_are_forbidden(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    _, event = await create_managed_event(client, db_session, clock)

    member = await login(client, db_session, clock)
    await add_member(db_session, event.organizer_id, member, role=OrganizerRole.MEMBER)
    member_response = await client.get(f"/api/v1/events/{event.id}/agenda-items")
    assert_response(member_response, 403)
    assert member_response.json()["error"]["code"] == "organizer_access_denied"

    await login(client, db_session, clock)
    await create_team(client, name="Foreign Team")
    foreign_response = await client.get(f"/api/v1/events/{event.id}/agenda-items")
    assert_response(foreign_response, 403)

    staff = await login(client, db_session, clock)
    await factories.create_event_staff(db_session, event, staff, role=EventRole.LEAD)
    staff_response = await client.post(
        f"/api/v1/events/{event.id}/agenda-items",
        json=item_payload(),
    )
    assert_response(staff_response, 403)
    assert staff_response.json()["error"]["code"] == "organizer_access_denied"


async def test_unauthenticated_requests_return_401(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    _, event = await create_managed_event(client, db_session, clock)
    client.cookies.clear()

    listed = await client.get(f"/api/v1/events/{event.id}/agenda-items")
    assert_response(listed, 401)

    created = await client.post(
        f"/api/v1/events/{event.id}/agenda-items",
        json=item_payload(),
    )
    assert_response(created, 401)


async def test_inactive_user_is_rejected_before_session_lookup(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    _, event = await create_managed_event(client, db_session, clock)
    _, session = await create_session_item(db_session, event)
    await login(client, db_session, clock, status=UserStatus.PENDING)
    speaker_id = uuid4()

    for session_id in (session.agenda_item_id, uuid4()):
        patched = await client.patch(
            f"/api/v1/sessions/{session_id}",
            json={"description": "Inactive user"},
        )
        assert_response(patched, 403)
        assert patched.json()["error"]["code"] == "inactive_user"

        listed = await client.get(f"/api/v1/sessions/{session_id}/speakers")
        assert_response(listed, 403)
        assert listed.json()["error"]["code"] == "inactive_user"

        detached = await client.delete(f"/api/v1/sessions/{session_id}/speakers/{speaker_id}")
        assert_response(detached, 403)
        assert detached.json()["error"]["code"] == "inactive_user"


async def test_cancelled_event_mutations_return_409(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    _, event = await create_managed_event(
        client,
        db_session,
        clock,
        status=EventStatus.CANCELLED,
    )
    item, session = await create_session_item(db_session, event)

    listed = await client.get(f"/api/v1/events/{event.id}/agenda-items")
    assert_response(listed, 200)

    created = await client.post(
        f"/api/v1/events/{event.id}/agenda-items",
        json=item_payload(),
    )
    assert_response(created, 409)
    assert created.json()["error"]["code"] == "event_cancelled"

    updated = await client.patch(
        f"/api/v1/events/{event.id}/agenda-items/{item.id}",
        json={"title": "Nope"},
    )
    assert_response(updated, 409)

    session_updated = await client.patch(
        f"/api/v1/sessions/{session.agenda_item_id}",
        json={"description": "Nope"},
    )
    assert_response(session_updated, 409)

    deleted = await client.delete(f"/api/v1/events/{event.id}/agenda-items/{item.id}")
    assert_response(deleted, 409)


async def test_create_session_item_creates_session_with_defaults(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    _, event = await create_managed_event(client, db_session, clock)

    response = await client.post(
        f"/api/v1/events/{event.id}/agenda-items",
        json=item_payload(type="SESSION"),
    )

    assert_response(response, 201)
    body = response.json()
    assert body["type"] == "SESSION"
    assert body["format"] == "TALK"
    assert body["status"] == "SCHEDULED"
    assert body["language"] == "EN"
    assert body["description"] is None

    session = await db_session.scalar(
        select(Session).where(Session.agenda_item_id == UUID(body["id"]))
    )
    assert session is not None
    assert session.format is SessionFormat.TALK
    assert session.status is SessionStatus.SCHEDULED


async def test_create_session_item_accepts_session_details(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    venue = await factories.create_venue(db_session)
    room = await factories.create_room(db_session, venue)
    _, event = await create_managed_event(client, db_session, clock, venue=venue)
    track = await factories.create_track(db_session, event)

    response = await client.post(
        f"/api/v1/events/{event.id}/agenda-items",
        json=item_payload(
            type="SESSION",
            session={
                "description": "A deep dive",
                "format": "WORKSHOP",
                "status": "SCHEDULED",
                "language": "SK",
                "onlineUrl": "https://example.com/live",
                "roomId": str(room.id),
                "trackId": str(track.id),
            },
        ),
    )

    assert_response(response, 201)
    body = response.json()
    assert body["description"] == "A deep dive"
    assert body["format"] == "WORKSHOP"
    assert body["language"] == "SK"
    assert body["onlineUrl"] == "https://example.com/live"
    assert body["room"]["name"] == "Room A"
    assert body["track"]["name"] == "Main track"


async def test_non_session_item_rejects_session_details(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    _, event = await create_managed_event(client, db_session, clock)

    response = await client.post(
        f"/api/v1/events/{event.id}/agenda-items",
        json=item_payload(session={"description": "Not allowed"}),
    )

    assert_response(response, 422)
    assert response.json()["error"]["code"] == "session_not_allowed_for_type"


async def test_create_rejects_invalid_equal_and_naive_ranges(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    _, event = await create_managed_event(client, db_session, clock)
    invalid_ranges = (
        {
            "startAt": "2026-05-01T10:00:00Z",
            "endAt": "2026-05-01T09:00:00Z",
        },
        {
            "startAt": "2026-05-01T09:00:00Z",
            "endAt": "2026-05-01T09:00:00Z",
        },
        {
            "startAt": "2026-05-01T09:00:00",
            "endAt": "2026-05-01T10:00:00",
        },
    )

    for time_slot in invalid_ranges:
        response = await client.post(
            f"/api/v1/events/{event.id}/agenda-items",
            json=item_payload(timeSlot=time_slot),
        )
        assert_response(response, 422)


async def test_patch_validates_the_merged_time_range(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    _, event = await create_managed_event(client, db_session, clock)
    created = await client.post(
        f"/api/v1/events/{event.id}/agenda-items",
        json=item_payload(),
    )
    item_id = created.json()["id"]

    response = await client.patch(
        f"/api/v1/events/{event.id}/agenda-items/{item_id}",
        json={"timeSlot": {"startAt": "2026-05-01T11:00:00Z"}},
    )

    assert_response(response, 422)
    assert response.json()["error"]["code"] == "validation_error"


async def test_invalid_time_slot_patch_does_not_mutate_stored_values(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    _, event = await create_managed_event(client, db_session, clock)
    created = await client.post(
        f"/api/v1/events/{event.id}/agenda-items",
        json=item_payload(),
    )
    assert_response(created, 201)
    item_id = created.json()["id"]
    expected_timezone = event.timezone

    response = await client.patch(
        f"/api/v1/events/{event.id}/agenda-items/{item_id}",
        json={
            "timeSlot": {
                "timezone": "Europe/Bucharest",
                "endAt": "2026-05-01T08:00:00Z",
            }
        },
    )

    assert_response(response, 422)
    fetched = await client.get(f"/api/v1/events/{event.id}/agenda-items/{item_id}")
    assert_response(fetched, 200)
    assert fetched.json()["timeSlot"]["timezone"] == expected_timezone
    assert fetched.json()["timeSlot"]["startAt"].startswith("2026-05-01T09:00:00")
    assert fetched.json()["timeSlot"]["endAt"].startswith("2026-05-01T10:00:00")

    db_session.expire_all()
    slot = await db_session.scalar(select(TimeSlot).where(TimeSlot.agenda_item_id == UUID(item_id)))
    assert slot is not None
    assert slot.timezone == expected_timezone
    assert slot.start_at == START
    assert slot.end_at == START + timedelta(hours=1)


async def test_management_list_orders_and_includes_draft_sessions(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    _, event = await create_managed_event(client, db_session, clock)
    await factories.create_agenda_item(
        db_session,
        event,
        title="Late first",
        start_at=START + timedelta(hours=2),
        order=1,
    )
    await factories.create_agenda_item(
        db_session,
        event,
        title="Early",
        start_at=START + timedelta(hours=1),
        order=5,
    )
    await factories.create_agenda_item(
        db_session,
        event,
        title="Late second",
        start_at=START + timedelta(hours=2),
        order=2,
    )
    draft_item = await factories.create_agenda_item(
        db_session,
        event,
        title="Draft session",
        type=AgendaItemType.SESSION,
        start_at=START + timedelta(hours=3),
    )
    await factories.create_session(db_session, draft_item, status=SessionStatus.DRAFT)

    response = await client.get(f"/api/v1/events/{event.id}/agenda-items")

    assert_response(response, 200)
    body = response.json()
    assert [item["title"] for item in body["items"]] == [
        "Early",
        "Late first",
        "Late second",
        "Draft session",
    ]
    assert body["total"] == 4

    page = await client.get(f"/api/v1/events/{event.id}/agenda-items?limit=2&offset=2")
    assert_response(page, 200)
    assert [item["title"] for item in page.json()["items"]] == [
        "Late second",
        "Draft session",
    ]
    assert page.json()["limit"] == 2
    assert page.json()["offset"] == 2

    public = await client.get(f"/api/v1/events/{event.slug}")
    assert_response(public, 200)
    assert [item["title"] for item in public.json()["agenda"]] == [
        "Early",
        "Late first",
        "Late second",
    ]


async def test_list_pagination_bounds(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    _, event = await create_managed_event(client, db_session, clock)

    for query in ("limit=0", "limit=101", "offset=-1"):
        response = await client.get(f"/api/v1/events/{event.id}/agenda-items?{query}")
        assert_response(response, 422)


async def test_update_session_fields_and_clear_nulls(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    venue = await factories.create_venue(db_session)
    room = await factories.create_room(db_session, venue)
    _, event = await create_managed_event(client, db_session, clock, venue=venue)
    track = await factories.create_track(db_session, event)
    item, session = await create_session_item(db_session, event)

    response = await client.patch(
        f"/api/v1/sessions/{session.agenda_item_id}",
        json={
            "description": "Updated description",
            "format": "PANEL",
            "status": "LIVE",
            "language": "RU",
            "onlineUrl": "https://example.com/panel",
            "roomId": str(room.id),
            "trackId": str(track.id),
        },
    )

    assert_response(response, 200)
    body = response.json()
    assert body["id"] == str(item.id)
    assert body["description"] == "Updated description"
    assert body["format"] == "PANEL"
    assert body["status"] == "LIVE"
    assert body["language"] == "RU"
    assert body["onlineUrl"] == "https://example.com/panel"
    assert body["room"]["name"] == "Room A"
    assert body["track"]["name"] == "Main track"

    for field in ("format", "status", "language"):
        rejected = await client.patch(
            f"/api/v1/sessions/{session.agenda_item_id}",
            json={field: None},
        )
        assert_response(rejected, 422)

    cleared = await client.patch(
        f"/api/v1/sessions/{session.agenda_item_id}",
        json={
            "description": None,
            "onlineUrl": None,
            "roomId": None,
            "trackId": None,
        },
    )
    assert_response(cleared, 200)
    cleared_body = cleared.json()
    assert cleared_body["description"] is None
    assert cleared_body["onlineUrl"] is None
    assert cleared_body["room"] is None
    assert cleared_body["track"] is None


async def test_update_session_rejects_unknown_and_foreign_tracks(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    user, event = await create_managed_event(client, db_session, clock)
    _, session = await create_session_item(db_session, event)

    unknown = await client.patch(
        f"/api/v1/sessions/{session.agenda_item_id}",
        json={"trackId": str(uuid4())},
    )
    assert_response(unknown, 422)
    assert unknown.json()["error"]["code"] == "unknown_track"

    other = await factories.create_event(
        db_session,
        organizer=await db_session.get(Organizer, event.organizer_id),
        created_by=user,
    )
    foreign_track = await factories.create_track(db_session, other)
    foreign = await client.patch(
        f"/api/v1/sessions/{session.agenda_item_id}",
        json={"trackId": str(foreign_track.id)},
    )
    assert_response(foreign, 422)
    assert foreign.json()["error"]["code"] == "unknown_track"


async def test_update_session_rejects_room_from_another_venue(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    venue = await factories.create_venue(db_session)
    other_venue = await factories.create_venue(
        db_session,
        name="Other venue",
        address="Elsewhere 1",
    )
    other_room = await factories.create_room(db_session, other_venue)
    _, event = await create_managed_event(client, db_session, clock, venue=venue)
    _, session = await create_session_item(db_session, event)

    response = await client.patch(
        f"/api/v1/sessions/{session.agenda_item_id}",
        json={"roomId": str(other_room.id)},
    )

    assert_response(response, 422)
    assert response.json()["error"]["code"] == "unknown_room"


async def test_speech_text_is_private_to_event_staff_and_organizers(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    _, event = await create_managed_event(client, db_session, clock)
    item, session = await create_session_item(db_session, event)
    script = "Welcome to the event.\nToday we will explore the future of networks."

    updated = await client.patch(
        f"/api/v1/sessions/{session.agenda_item_id}",
        json={"speechText": script},
    )
    assert_response(updated, 200)

    speeches = await client.get(f"/api/v1/events/{event.id}/speeches")
    assert_response(speeches, 200)
    assert speeches.json()["items"][0]["id"] == str(item.id)
    assert speeches.json()["items"][0]["speechText"] == script

    public = await client.get(f"/api/v1/events/{event.slug}")
    assert_response(public, 200)
    assert "speechText" not in public.json()["agenda"][0]

    await login(client, db_session, clock)
    forbidden = await client.get(f"/api/v1/events/{event.id}/speeches")
    assert_response(forbidden, 403)

    staff = await login(client, db_session, clock)
    await factories.create_event_staff(db_session, event, staff, role=EventRole.STAFF)
    visible_to_staff = await client.get(f"/api/v1/events/{event.id}/speeches")
    assert_response(visible_to_staff, 200)
    assert visible_to_staff.json()["items"][0]["speechText"] == script

    cannot_edit = await client.patch(
        f"/api/v1/sessions/{session.agenda_item_id}",
        json={"speechText": "Changed by staff"},
    )
    assert_response(cannot_edit, 403)


async def test_session_speakers_attach_replace_list_and_detach(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    _, event = await create_managed_event(client, db_session, clock)
    _, session = await create_session_item(db_session, event)
    first = await factories.create_speaker(db_session, name="Ada Lovelace")
    second = await factories.create_speaker(db_session, name="Grace Hopper")
    session_id = session.agenda_item_id

    attached = await client.put(
        f"/api/v1/sessions/{session_id}/speakers/{first.id}",
        json={"role": "MODERATOR"},
    )
    assert_response(attached, 201)
    assert attached.headers["location"] == (f"/api/v1/sessions/{session_id}/speakers/{first.id}")
    assert attached.json()["role"] == "MODERATOR"
    assert attached.json()["speaker"]["name"] == "Ada Lovelace"

    await client.put(
        f"/api/v1/sessions/{session_id}/speakers/{second.id}",
        json={"role": "HOST"},
    )

    listed = await client.get(f"/api/v1/sessions/{session_id}/speakers")
    assert_response(listed, 200)
    assert [(row["speaker"]["name"], row["role"]) for row in listed.json()] == [
        ("Ada Lovelace", "MODERATOR"),
        ("Grace Hopper", "HOST"),
    ]

    replaced = await client.put(
        f"/api/v1/sessions/{session_id}/speakers/{first.id}",
        json={"role": "HOST"},
    )
    assert_response(replaced, 200)
    assert replaced.json()["role"] == "HOST"

    detached = await client.delete(f"/api/v1/sessions/{session_id}/speakers/{first.id}")
    assert_response(detached, 204)
    again = await client.delete(f"/api/v1/sessions/{session_id}/speakers/{first.id}")
    assert_response(again, 204)

    remaining = await client.get(f"/api/v1/sessions/{session_id}/speakers")
    assert_response(remaining, 200)
    assert [row["speaker"]["name"] for row in remaining.json()] == ["Grace Hopper"]


async def test_create_and_attach_speaker_reuses_email_and_keeps_it_private(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    _, event = await create_managed_event(client, db_session, clock)
    _, session = await create_session_item(db_session, event)
    session_id = session.agenda_item_id

    created = await client.post(
        f"/api/v1/sessions/{session_id}/speakers",
        json={
            "name": "Ada Lovelace",
            "email": "ADA.LOVELACE@example.com",
            "role": "SPEAKER",
        },
    )

    assert_response(created, 201)
    assert created.headers["location"] == (
        f"/api/v1/sessions/{session_id}/speakers/{created.json()['speaker']['id']}"
    )
    assert created.json()["speaker"]["name"] == "Ada Lovelace"
    assert "email" not in created.json()["speaker"]

    repeated = await client.post(
        f"/api/v1/sessions/{session_id}/speakers",
        json={
            "name": "A different name",
            "email": "ada.lovelace@example.com",
            "role": "MODERATOR",
        },
    )

    assert_response(repeated, 200)
    assert repeated.json()["speaker"]["id"] == created.json()["speaker"]["id"]
    assert repeated.json()["speaker"]["name"] == "Ada Lovelace"
    assert repeated.json()["role"] == "MODERATOR"
    assert await db_session.scalar(select(func.count()).select_from(SessionSpeaker)) == 1

    speaker = await db_session.get(Speaker, UUID(created.json()["speaker"]["id"]))
    assert speaker is not None
    assert speaker.email == "ada.lovelace@example.com"

    openapi = (await client.get("/openapi.json")).json()
    assignment_responses = openapi["paths"]["/api/v1/sessions/{session_id}/speakers"]["post"][
        "responses"
    ]
    assert (
        assignment_responses["200"]["content"]["application/json"]["schema"]["$ref"]
        == "#/components/schemas/SpeakerAssignment"
    )
    assert (
        assignment_responses["201"]["content"]["application/json"]["schema"]["$ref"]
        == "#/components/schemas/SpeakerAssignment"
    )
    assert "email" not in openapi["components"]["schemas"]["SpeakerRead"]["properties"]

    public = await client.get(f"/api/v1/events/{event.slug}")
    assert_response(public, 200)
    public_speakers = [
        assignment["speaker"] for item in public.json()["agenda"] for assignment in item["speakers"]
    ]
    assert public_speakers[0]["name"] == "Ada Lovelace"
    assert "email" not in public_speakers[0]

    staff = await login(client, db_session, clock)
    await factories.create_event_staff(db_session, event, staff, role=EventRole.STAFF)
    forbidden = await client.post(
        f"/api/v1/sessions/{session_id}/speakers",
        json={
            "name": "Grace Hopper",
            "email": "grace@example.com",
        },
    )
    assert_response(forbidden, 403)


async def test_attach_unknown_speaker_returns_404(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    _, event = await create_managed_event(client, db_session, clock)
    _, session = await create_session_item(db_session, event)

    response = await client.put(
        f"/api/v1/sessions/{session.agenda_item_id}/speakers/{uuid4()}",
        json={"role": "SPEAKER"},
    )

    assert_response(response, 404)
    assert response.json()["error"]["code"] == "speaker_not_found"


async def test_missing_event_and_session_return_404(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    await login(client, db_session, clock)

    event = await client.get(f"/api/v1/events/{uuid4()}/agenda-items")
    assert_response(event, 404)
    assert event.json()["error"]["code"] == "event_not_found"

    session = await client.patch(
        f"/api/v1/sessions/{uuid4()}",
        json={"description": "Missing"},
    )
    assert_response(session, 404)
    assert session.json()["error"]["code"] == "session_not_found"


async def test_delete_item_cascades_children_and_keeps_speaker_rows(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    _, event = await create_managed_event(client, db_session, clock)
    item, session = await create_session_item(db_session, event)
    speaker = await factories.create_speaker(db_session, name="Ada Lovelace")
    await factories.attach_speaker(db_session, session, speaker)
    kept = await factories.create_agenda_item(
        db_session,
        event,
        title="Still there",
        start_at=START + timedelta(hours=2),
    )

    deleted = await client.delete(f"/api/v1/events/{event.id}/agenda-items/{item.id}")

    assert_response(deleted, 204)
    for model, condition in (
        (AgendaItem, AgendaItem.id == item.id),
        (TimeSlot, TimeSlot.agenda_item_id == item.id),
        (Session, Session.agenda_item_id == item.id),
        (SessionSpeaker, SessionSpeaker.session_id == item.id),
    ):
        count = await db_session.scalar(select(func.count()).select_from(model).where(condition))
        assert count == 0

    assert await db_session.get(Speaker, speaker.id) is not None
    assert await db_session.get(AgendaItem, kept.id) is not None

    public = await client.get(f"/api/v1/events/{event.slug}")
    assert_response(public, 200)
    assert [entry["title"] for entry in public.json()["agenda"]] == ["Still there"]
