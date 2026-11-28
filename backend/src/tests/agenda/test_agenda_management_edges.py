"""Edge and regression tests for agenda management (issue #88).

These complement ``test_agenda_management.py`` and focus on boundaries:
timezone/offset handling, ordering ties, pagination bounds, cross-event
scoping, speaker upsert semantics, explicit-null policy and delete side
effects on other domains.
"""

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

from httpx import AsyncClient
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.agenda.enums import AgendaItemType, SessionStatus
from app.agenda.models import Session, SessionSpeaker
from app.events.enums import EventStatus
from app.events.models import Event, Venue
from app.organizers.enums import EventRole, OrganizerRole
from app.organizers.models import Organizer
from app.users.models import User, UserStatus
from tests import factories
from tests.helpers import add_member, authenticate, login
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


def parse_instant(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


async def managed_event(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
    *,
    venue: Venue | None = None,
    organizer: Organizer | None = None,
    user: User | None = None,
    **overrides: Any,
) -> tuple[User, Event]:
    if user is None:
        user = await login(client, db_session, clock)
    if organizer is None:
        organizer = await factories.create_organizer(db_session)
        await factories.create_membership(
            db_session,
            organizer,
            user,
            role=OrganizerRole.OWNER,
        )
    event = await factories.create_event(
        db_session,
        organizer=organizer,
        created_by=user,
        venue=venue,
        **overrides,
    )
    return user, event


async def session_item(
    db_session: AsyncSession,
    event: Event,
    *,
    start_at: datetime = START,
    **overrides: Any,
) -> tuple[Any, Session]:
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


# ---------------------------------------------------------------------------
# 1. Time zones, offsets and DST
# ---------------------------------------------------------------------------


async def test_create_compares_aware_instants_across_offsets(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    _, event = await managed_event(client, db_session, clock)
    url = f"/api/v1/events/{event.id}/agenda-items"

    # 11:00+02:00 is 09:00Z, so this range is valid even though the wall-clock
    # strings would sort the other way round.
    valid = await client.post(
        url,
        json=item_payload(
            timeSlot={
                "startAt": "2026-05-01T11:00:00+02:00",
                "endAt": "2026-05-01T10:00:00Z",
            }
        ),
    )
    assert_response(valid, 201)
    slot = valid.json()["timeSlot"]
    assert parse_instant(slot["startAt"]) == datetime(2026, 5, 1, 9, 0, tzinfo=UTC)
    assert parse_instant(slot["endAt"]) == datetime(2026, 5, 1, 10, 0, tzinfo=UTC)

    # Europe/Berlin spring-forward: 01:30+01:00 and 03:30+02:00 are one hour apart.
    dst = await client.post(
        url,
        json=item_payload(
            timeSlot={
                "startAt": "2026-03-29T01:30:00+01:00",
                "endAt": "2026-03-29T03:30:00+02:00",
            }
        ),
    )
    assert_response(dst, 201)
    dst_slot = dst.json()["timeSlot"]
    assert parse_instant(dst_slot["endAt"]) - parse_instant(dst_slot["startAt"]) == timedelta(
        hours=1
    )

    # Different offsets, same instant -> still an empty range.
    equal = await client.post(
        url,
        json=item_payload(
            timeSlot={
                "startAt": "2026-05-01T11:00:00+02:00",
                "endAt": "2026-05-01T09:00:00Z",
            }
        ),
    )
    assert_response(equal, 422)
    assert equal.json()["error"]["code"] == "validation_error"


async def test_timezone_defaults_to_event_and_accepts_explicit_iana_zone(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    _, event = await managed_event(client, db_session, clock)
    assert event.timezone == "Europe/Berlin"
    url = f"/api/v1/events/{event.id}/agenda-items"

    defaulted = await client.post(url, json=item_payload())
    assert_response(defaulted, 201)
    assert defaulted.json()["timeSlot"]["timezone"] == "Europe/Berlin"

    explicit = await client.post(
        url,
        json=item_payload(
            timeSlot={
                "startAt": "2026-05-01T09:00:00Z",
                "endAt": "2026-05-01T10:00:00Z",
                "timezone": "America/New_York",
            }
        ),
    )
    assert_response(explicit, 201)
    assert explicit.json()["timeSlot"]["timezone"] == "America/New_York"

    invalid = await client.post(
        url,
        json=item_payload(
            timeSlot={
                "startAt": "2026-05-01T09:00:00Z",
                "endAt": "2026-05-01T10:00:00Z",
                "timezone": "Mars/Olympus",
            }
        ),
    )
    assert_response(invalid, 422)
    assert invalid.json()["error"]["code"] == "validation_error"


async def test_patch_time_range_compares_instants_and_rejects_naive_values(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    _, event = await managed_event(client, db_session, clock)
    created = await client.post(
        f"/api/v1/events/{event.id}/agenda-items",
        json=item_payload(),
    )
    assert_response(created, 201)
    item_url = f"/api/v1/events/{event.id}/agenda-items/{created.json()['id']}"

    # Move the start to 08:00Z, expressed with a +02:00 offset.
    moved = await client.patch(
        item_url,
        json={"timeSlot": {"startAt": "2026-05-01T10:00:00+02:00"}},
    )
    assert_response(moved, 200)
    assert parse_instant(moved.json()["timeSlot"]["startAt"]) == datetime(
        2026, 5, 1, 8, 0, tzinfo=UTC
    )

    equal = await client.patch(
        item_url,
        json={"timeSlot": {"endAt": "2026-05-01T10:00:00+02:00"}},
    )
    assert_response(equal, 422)
    assert equal.json()["error"]["code"] == "validation_error"

    naive = await client.patch(
        item_url,
        json={"timeSlot": {"startAt": "2026-05-01T08:00:00"}},
    )
    assert_response(naive, 422)

    timezone_only = await client.patch(
        item_url,
        json={"timeSlot": {"timezone": "America/New_York"}},
    )
    assert_response(timezone_only, 200)
    body = timezone_only.json()["timeSlot"]
    assert body["timezone"] == "America/New_York"
    assert parse_instant(body["startAt"]) == datetime(2026, 5, 1, 8, 0, tzinfo=UTC)
    assert parse_instant(body["endAt"]) == datetime(2026, 5, 1, 10, 0, tzinfo=UTC)

    empty = await client.patch(item_url, json={"timeSlot": {}})
    assert_response(empty, 200)
    assert empty.json()["timeSlot"] == body

    null_timezone = await client.patch(item_url, json={"timeSlot": {"timezone": None}})
    assert_response(null_timezone, 422)


# ---------------------------------------------------------------------------
# 2. Ordering ties
# ---------------------------------------------------------------------------


async def test_ordering_ties_fall_back_to_id_for_management_and_public(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    _, event = await managed_event(client, db_session, clock)
    same_start = START + timedelta(hours=1)
    tied = [
        await factories.create_agenda_item(
            db_session,
            event,
            title=f"Tied {index}",
            start_at=same_start,
            order=4,
        )
        for index in range(3)
    ]
    draft = await factories.create_agenda_item(
        db_session,
        event,
        title="Draft secret",
        type=AgendaItemType.SESSION,
        start_at=same_start,
        order=4,
    )
    await factories.create_session(db_session, draft, status=SessionStatus.DRAFT)

    expected = [str(item.id) for item in sorted([*tied, draft], key=lambda item: item.id)]

    listed = await client.get(f"/api/v1/events/{event.id}/agenda-items")
    assert_response(listed, 200)
    assert [item["id"] for item in listed.json()["items"]] == expected
    assert listed.json()["total"] == 4

    public = await client.get(f"/api/v1/events/{event.slug}")
    assert_response(public, 200)
    visible = [item_id for item_id in expected if item_id != str(draft.id)]
    assert [item["id"] for item in public.json()["agenda"]] == visible


# ---------------------------------------------------------------------------
# 3. Pagination bounds
# ---------------------------------------------------------------------------


async def test_pagination_total_is_stable_and_bounds_are_enforced(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    _, event = await managed_event(client, db_session, clock)
    for hour in (1, 2, 3):
        await factories.create_agenda_item(
            db_session,
            event,
            title=f"Slot {hour}",
            start_at=START + timedelta(hours=hour),
        )
    url = f"/api/v1/events/{event.id}/agenda-items"

    full = await client.get(f"{url}?limit=100")
    assert_response(full, 200)
    assert len(full.json()["items"]) == 3
    assert full.json()["total"] == 3
    assert full.json()["limit"] == 100
    assert full.json()["offset"] == 0

    first = await client.get(f"{url}?limit=1&offset=0")
    second = await client.get(f"{url}?limit=1&offset=1")
    assert_response(first, 200)
    assert_response(second, 200)
    assert first.json()["items"][0]["id"] != second.json()["items"][0]["id"]
    assert first.json()["total"] == second.json()["total"] == 3

    at_end = await client.get(f"{url}?offset=3")
    assert_response(at_end, 200)
    assert at_end.json()["items"] == []
    assert at_end.json()["total"] == 3
    assert at_end.json()["offset"] == 3

    far = await client.get(f"{url}?offset=250")
    assert_response(far, 200)
    assert far.json()["items"] == []
    assert far.json()["total"] == 3

    for query in ("limit=0", "limit=-1", "limit=101", "offset=-1"):
        response = await client.get(f"{url}?{query}")
        assert_response(response, 422)
        assert response.json()["error"]["code"] == "validation_error"


# ---------------------------------------------------------------------------
# 4. Cross-event scoping
# ---------------------------------------------------------------------------


async def test_item_lookup_is_scoped_to_the_event(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    user, event_a = await managed_event(client, db_session, clock)
    organizer = await db_session.get(Organizer, event_a.organizer_id)
    assert organizer is not None
    event_b = await factories.create_event(
        db_session,
        organizer=organizer,
        created_by=user,
    )
    item_a, _ = await session_item(db_session, event_a)

    foreign_url = f"/api/v1/events/{event_b.id}/agenda-items/{item_a.id}"

    fetched = await client.get(foreign_url)
    assert_response(fetched, 404)
    assert fetched.json()["error"]["code"] == "agenda_item_not_found"

    updated = await client.patch(foreign_url, json={"title": "Nope"})
    assert_response(updated, 404)
    assert updated.json()["error"]["code"] == "agenda_item_not_found"

    deleted = await client.delete(foreign_url)
    assert_response(deleted, 404)
    assert deleted.json()["error"]["code"] == "agenda_item_not_found"

    own = await client.get(f"/api/v1/events/{event_a.id}/agenda-items/{item_a.id}")
    assert_response(own, 200)

    listed = await client.get(f"/api/v1/events/{event_b.id}/agenda-items")
    assert_response(listed, 200)
    assert listed.json()["total"] == 0
    assert listed.json()["items"] == []


async def test_session_routes_are_team_scoped_not_event_scoped(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    _, event = await managed_event(client, db_session, clock)

    foreign_owner = await factories.create_user(
        db_session,
        email=f"foreign-{uuid4().hex[:8]}@example.com",
    )
    foreign_organizer = await factories.create_organizer(db_session, name="Foreign Team")
    await factories.create_membership(
        db_session,
        foreign_organizer,
        foreign_owner,
        role=OrganizerRole.OWNER,
    )
    foreign_event = await factories.create_event(
        db_session,
        organizer=foreign_organizer,
        created_by=foreign_owner,
    )
    _, foreign_session = await session_item(db_session, foreign_event)
    speaker = await factories.create_speaker(db_session, name="Foreign speaker")
    foreign_base = f"/api/v1/sessions/{foreign_session.agenda_item_id}"

    # There is no event id in the session routes: a session of another team is
    # rejected by the team-role check (403), consistent with every other route.
    denied = await client.patch(foreign_base, json={"description": "Nope"})
    assert_response(denied, 403)
    assert denied.json()["error"]["code"] == "organizer_access_denied"

    for response in (
        await client.get(f"{foreign_base}/speakers"),
        await client.put(
            f"{foreign_base}/speakers/{speaker.id}",
            json={"role": "SPEAKER"},
        ),
        await client.delete(f"{foreign_base}/speakers/{speaker.id}"),
    ):
        assert_response(response, 403)

    # An agenda item that is not a session is a missing session.
    plain = await factories.create_agenda_item(db_session, event, title="Not a session")
    missing = await client.patch(f"/api/v1/sessions/{plain.id}", json={"description": "Nope"})
    assert_response(missing, 404)
    assert missing.json()["error"]["code"] == "session_not_found"

    missing_speakers = await client.get(f"/api/v1/sessions/{plain.id}/speakers")
    assert_response(missing_speakers, 404)


# ---------------------------------------------------------------------------
# 5. Speaker upsert and speaker deletion
# ---------------------------------------------------------------------------


async def test_speaker_upsert_is_idempotent_and_keeps_link_count(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    _, event = await managed_event(client, db_session, clock)
    item, _ = await session_item(db_session, event)
    first = await factories.create_speaker(db_session, name="Ada Lovelace")
    second = await factories.create_speaker(db_session, name="Grace Hopper")
    base = f"/api/v1/sessions/{item.id}/speakers"

    created_first = await client.put(f"{base}/{first.id}", json={"role": "MODERATOR"})
    assert_response(created_first, 201)
    created_second = await client.put(f"{base}/{second.id}", json={"role": "HOST"})
    assert_response(created_second, 201)

    replaced = await client.put(f"{base}/{first.id}", json={"role": "HOST"})
    assert_response(replaced, 200)
    assert replaced.json()["role"] == "HOST"

    # Repeating the exact same PUT is a replace, not a create.
    repeated = await client.put(f"{base}/{first.id}", json={"role": "HOST"})
    assert_response(repeated, 200)

    count = await db_session.scalar(
        select(func.count()).select_from(SessionSpeaker).where(SessionSpeaker.session_id == item.id)
    )
    assert count == 2

    listed = await client.get(base)
    assert_response(listed, 200)
    assert [(row["speaker"]["name"], row["role"]) for row in listed.json()] == [
        ("Ada Lovelace", "HOST"),
        ("Grace Hopper", "HOST"),
    ]

    for _ in range(2):
        detached = await client.delete(f"{base}/{first.id}")
        assert_response(detached, 204)

    remaining = await client.get(base)
    assert_response(remaining, 200)
    assert [row["speaker"]["name"] for row in remaining.json()] == ["Grace Hopper"]


async def test_deleting_speaker_cascades_link_but_keeps_session(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    _, event = await managed_event(client, db_session, clock)
    item, session = await session_item(db_session, event)
    speaker = await factories.create_speaker(db_session, name="Ada Lovelace")
    await factories.attach_speaker(db_session, session, speaker)
    item_id = item.id
    speaker_id = speaker.id

    await db_session.delete(speaker)
    await db_session.flush()

    link_count = await db_session.scalar(
        text("SELECT count(*) FROM session_speakers WHERE speaker_id = :speaker_id"),
        {"speaker_id": speaker_id},
    )
    assert link_count == 0
    session_count = await db_session.scalar(
        text("SELECT count(*) FROM sessions WHERE agenda_item_id = :item_id"),
        {"item_id": item_id},
    )
    assert session_count == 1

    listed = await client.get(f"/api/v1/sessions/{item_id}/speakers")
    assert_response(listed, 200)
    assert listed.json() == []


# ---------------------------------------------------------------------------
# 6. Session PATCH: explicit null policy and no-ops
# ---------------------------------------------------------------------------


async def test_session_patch_explicit_nulls_and_noops(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    venue = await factories.create_venue(db_session)
    room = await factories.create_room(db_session, venue)
    _, event = await managed_event(client, db_session, clock, venue=venue)
    track = await factories.create_track(db_session, event)
    item, _ = await session_item(db_session, event)
    url = f"/api/v1/sessions/{item.id}"

    populated = await client.patch(
        url,
        json={
            "description": "Details",
            "format": "WORKSHOP",
            "status": "LIVE",
            "language": "SK",
            "onlineUrl": "https://example.com/live",
            "roomId": str(room.id),
            "trackId": str(track.id),
        },
    )
    assert_response(populated, 200)
    snapshot = populated.json()

    noop = await client.patch(url, json={})
    assert_response(noop, 200)
    assert noop.json() == snapshot

    same = await client.patch(
        url,
        json={"format": "WORKSHOP", "status": "LIVE", "language": "SK"},
    )
    assert_response(same, 200)
    assert same.json()["format"] == "WORKSHOP"
    assert same.json()["status"] == "LIVE"
    assert same.json()["language"] == "SK"

    for field in ("format", "status", "language"):
        rejected = await client.patch(url, json={field: None})
        assert_response(rejected, 422)
        assert rejected.json()["error"]["code"] == "validation_error"

    invalid_enum = await client.patch(url, json={"format": "PODCAST"})
    assert_response(invalid_enum, 422)

    cleared = await client.patch(
        url,
        json={"description": None, "onlineUrl": None, "roomId": None, "trackId": None},
    )
    assert_response(cleared, 200)
    body = cleared.json()
    assert body["description"] is None
    assert body["onlineUrl"] is None
    assert body["room"] is None
    assert body["track"] is None
    assert body["format"] == "WORKSHOP"
    assert body["status"] == "LIVE"
    assert body["language"] == "SK"


# ---------------------------------------------------------------------------
# 7. Room and track scoping on create
# ---------------------------------------------------------------------------


async def test_create_validates_room_and_track_scope(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    venue = await factories.create_venue(db_session)
    room = await factories.create_room(db_session, venue)
    other_venue = await factories.create_venue(
        db_session,
        name="Other venue",
        address="Elsewhere 1",
    )
    other_room = await factories.create_room(db_session, other_venue)

    user, event = await managed_event(client, db_session, clock, venue=venue)
    own_track = await factories.create_track(db_session, event)
    foreign_owner = await factories.create_user(
        db_session,
        email=f"track-owner-{uuid4().hex[:8]}@example.com",
    )
    foreign_organizer = await factories.create_organizer(db_session, name="Track Team")
    await factories.create_membership(
        db_session,
        foreign_organizer,
        foreign_owner,
        role=OrganizerRole.OWNER,
    )
    foreign_event = await factories.create_event(
        db_session,
        organizer=foreign_organizer,
        created_by=foreign_owner,
    )
    foreign_track = await factories.create_track(db_session, foreign_event)
    url = f"/api/v1/events/{event.id}/agenda-items"

    unknown_room = await client.post(
        url,
        json=item_payload(type="SESSION", session={"roomId": str(uuid4())}),
    )
    assert_response(unknown_room, 422)
    assert unknown_room.json()["error"]["code"] == "unknown_room"

    wrong_venue = await client.post(
        url,
        json=item_payload(type="SESSION", session={"roomId": str(other_room.id)}),
    )
    assert_response(wrong_venue, 422)
    assert wrong_venue.json()["error"]["code"] == "unknown_room"

    foreign_track_response = await client.post(
        url,
        json=item_payload(type="SESSION", session={"trackId": str(foreign_track.id)}),
    )
    assert_response(foreign_track_response, 422)
    assert foreign_track_response.json()["error"]["code"] == "unknown_track"

    valid = await client.post(
        url,
        json=item_payload(
            type="SESSION",
            session={"roomId": str(room.id), "trackId": str(own_track.id)},
        ),
    )
    assert_response(valid, 201)
    assert valid.json()["room"]["name"] == "Room A"
    assert valid.json()["track"]["name"] == "Main track"

    organizer = await db_session.get(Organizer, event.organizer_id)
    assert organizer is not None
    no_venue_event = await factories.create_event(
        db_session,
        organizer=organizer,
        created_by=user,
    )
    no_venue = await client.post(
        f"/api/v1/events/{no_venue_event.id}/agenda-items",
        json=item_payload(type="SESSION", session={"roomId": str(room.id)}),
    )
    assert_response(no_venue, 422)
    assert no_venue.json()["error"]["code"] == "unknown_room"


# ---------------------------------------------------------------------------
# 8. Type coherence
# ---------------------------------------------------------------------------


async def test_type_is_immutable_and_title_change_keeps_session(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    _, event = await managed_event(client, db_session, clock)
    item, _ = await session_item(db_session, event)
    await client.patch(
        f"/api/v1/sessions/{item.id}",
        json={"description": "Keep me"},
    )
    item_url = f"/api/v1/events/{event.id}/agenda-items/{item.id}"

    changed_type = await client.patch(item_url, json={"type": "MAIN_PROGRAM"})
    assert_response(changed_type, 200)
    assert changed_type.json()["type"] == "SESSION"
    assert changed_type.json()["description"] == "Keep me"

    renamed = await client.patch(item_url, json={"title": "Renamed session"})
    assert_response(renamed, 200)
    assert renamed.json()["title"] == "Renamed session"
    assert renamed.json()["type"] == "SESSION"
    assert renamed.json()["description"] == "Keep me"
    assert renamed.json()["format"] == "TALK"

    session_row = await db_session.scalar(select(Session).where(Session.agenda_item_id == item.id))
    assert session_row is not None
    assert session_row.description == "Keep me"


# ---------------------------------------------------------------------------
# 9. Delete side effects across domains
# ---------------------------------------------------------------------------


async def test_delete_item_cascades_selections_and_nulls_notifications(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    _, event = await managed_event(client, db_session, clock)
    item, session = await session_item(db_session, event)
    speaker = await factories.create_speaker(db_session, name="Ada Lovelace")
    await factories.attach_speaker(db_session, session, speaker)
    attendee = await factories.create_user(
        db_session,
        email=f"attendee-{uuid4().hex[:8]}@example.com",
    )
    await factories.create_agenda_selection(db_session, attendee, item)
    notification = await factories.create_scheduled_notification(
        db_session,
        user=attendee,
        send_at=START + timedelta(days=1),
        event_id=event.id,
        agenda_item_id=item.id,
        dedupe_key=f"{attendee.id}:{item.id}:reminder",
    )

    deleted = await client.delete(f"/api/v1/events/{event.id}/agenda-items/{item.id}")
    assert_response(deleted, 204)

    async def count(query: str, **params: Any) -> int:
        value = await db_session.scalar(text(query), params)
        assert value is not None
        return int(value)

    assert (
        await count("SELECT count(*) FROM agenda_items WHERE id = :item_id", item_id=item.id) == 0
    )
    assert (
        await count(
            "SELECT count(*) FROM time_slots WHERE agenda_item_id = :item_id",
            item_id=item.id,
        )
        == 0
    )
    assert (
        await count(
            "SELECT count(*) FROM sessions WHERE agenda_item_id = :item_id",
            item_id=item.id,
        )
        == 0
    )
    assert (
        await count(
            "SELECT count(*) FROM session_speakers WHERE session_id = :item_id",
            item_id=item.id,
        )
        == 0
    )
    # AgendaSelection has ON DELETE CASCADE.
    assert (
        await count(
            "SELECT count(*) FROM agenda_selections WHERE agenda_item_id = :item_id",
            item_id=item.id,
        )
        == 0
    )
    # ScheduledNotification has ON DELETE SET NULL, so the row survives.
    assert (
        await count(
            "SELECT count(*) FROM scheduled_notifications WHERE id = :notification_id",
            notification_id=notification.id,
        )
        == 1
    )
    remaining = await db_session.scalar(
        text("SELECT agenda_item_id FROM scheduled_notifications WHERE id = :notification_id"),
        {"notification_id": notification.id},
    )
    assert remaining is None
    assert (
        await count("SELECT count(*) FROM speakers WHERE id = :speaker_id", speaker_id=speaker.id)
        == 1
    )

    public = await client.get(f"/api/v1/events/{event.slug}")
    assert_response(public, 200)
    assert public.json()["agenda"] == []


# ---------------------------------------------------------------------------
# 10. Draft visibility after a management PATCH
# ---------------------------------------------------------------------------


async def test_management_keeps_draft_sessions_public_hides_them(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    _, event = await managed_event(client, db_session, clock)
    item, _ = await session_item(db_session, event)

    before = await client.get(f"/api/v1/events/{event.slug}")
    assert_response(before, 200)
    assert [entry["id"] for entry in before.json()["agenda"]] == [str(item.id)]

    to_draft = await client.patch(
        f"/api/v1/sessions/{item.id}",
        json={"status": "DRAFT"},
    )
    assert_response(to_draft, 200)
    assert to_draft.json()["status"] == "DRAFT"

    management = await client.get(f"/api/v1/events/{event.id}/agenda-items")
    assert_response(management, 200)
    assert [entry["id"] for entry in management.json()["items"]] == [str(item.id)]

    hidden = await client.get(f"/api/v1/events/{event.slug}")
    assert_response(hidden, 200)
    assert hidden.json()["agenda"] == []

    back = await client.patch(
        f"/api/v1/sessions/{item.id}",
        json={"status": "SCHEDULED"},
    )
    assert_response(back, 200)
    visible = await client.get(f"/api/v1/events/{event.slug}")
    assert_response(visible, 200)
    assert [entry["id"] for entry in visible.json()["agenda"]] == [str(item.id)]


# ---------------------------------------------------------------------------
# 11. Permissions and missing resources
# ---------------------------------------------------------------------------


async def test_permission_matrix_and_unknown_resources(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    owner, event = await managed_event(client, db_session, clock)
    item, _ = await session_item(db_session, event)
    base = f"/api/v1/events/{event.id}/agenda-items"
    speaker = await factories.create_speaker(db_session, name="Ada Lovelace")

    foreign_manager = await login(client, db_session, clock)
    foreign_org = await factories.create_organizer(db_session, name="Foreign Team")
    await factories.create_membership(
        db_session,
        foreign_org,
        foreign_manager,
        role=OrganizerRole.MANAGER,
    )
    foreign = await client.get(base)
    assert_response(foreign, 403)
    assert foreign.json()["error"]["code"] == "organizer_access_denied"

    member = await login(client, db_session, clock)
    await add_member(db_session, event.organizer_id, member, role=OrganizerRole.MEMBER)
    for response in (
        await client.get(base),
        await client.post(base, json=item_payload(title="Nope")),
        await client.patch(f"{base}/{item.id}", json={"title": "Nope"}),
        await client.delete(f"{base}/{item.id}"),
    ):
        assert_response(response, 403)
        assert response.json()["error"]["code"] == "organizer_access_denied"

    staff = await login(client, db_session, clock)
    await factories.create_event_staff(db_session, event, staff, role=EventRole.LEAD)
    for response in (
        await client.get(base),
        await client.post(base, json=item_payload(title="Nope")),
        await client.patch(f"/api/v1/sessions/{item.id}", json={"description": "Nope"}),
        await client.put(
            f"/api/v1/sessions/{item.id}/speakers/{speaker.id}",
            json={"role": "SPEAKER"},
        ),
    ):
        assert_response(response, 403)

    await login(client, db_session, clock, status=UserStatus.PENDING)
    inactive = await client.get(base)
    assert_response(inactive, 403)
    assert inactive.json()["error"]["code"] == "inactive_user"

    # Back to the event owner for the missing-resource checks.
    await authenticate(client, db_session, clock, owner)
    unknown_event = uuid4()
    for response in (
        await client.get(f"/api/v1/events/{unknown_event}/agenda-items"),
        await client.post(
            f"/api/v1/events/{unknown_event}/agenda-items",
            json=item_payload(),
        ),
        await client.patch(
            f"/api/v1/events/{unknown_event}/agenda-items/{item.id}",
            json={"title": "Nope"},
        ),
        await client.delete(f"/api/v1/events/{unknown_event}/agenda-items/{item.id}"),
    ):
        assert_response(response, 404)
        assert response.json()["error"]["code"] == "event_not_found"

    missing_item = await client.get(f"{base}/{uuid4()}")
    assert_response(missing_item, 404)
    assert missing_item.json()["error"]["code"] == "agenda_item_not_found"

    missing_session = await client.patch(
        f"/api/v1/sessions/{uuid4()}",
        json={"description": "Nope"},
    )
    assert_response(missing_session, 404)
    assert missing_session.json()["error"]["code"] == "session_not_found"

    client.cookies.clear()
    for response in (
        await client.get(base),
        await client.post(base, json=item_payload()),
        await client.patch(f"{base}/{item.id}", json={"title": "Nope"}),
        await client.delete(f"{base}/{item.id}"),
        await client.get(f"/api/v1/sessions/{item.id}/speakers"),
        await client.put(
            f"/api/v1/sessions/{item.id}/speakers/{speaker.id}",
            json={"role": "SPEAKER"},
        ),
    ):
        assert_response(response, 401)
        assert response.json()["error"]["code"] == "unauthenticated"


# ---------------------------------------------------------------------------
# 12. Empty and invalid payloads
# ---------------------------------------------------------------------------


async def test_empty_and_invalid_payloads_are_rejected(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    _, event = await managed_event(client, db_session, clock)
    base = f"/api/v1/events/{event.id}/agenda-items"

    for payload in (
        {},
        item_payload(title="   "),
        item_payload(title=""),
        item_payload(order=-1),
        item_payload(type="UNKNOWN"),
    ):
        response = await client.post(base, json=payload)
        assert_response(response, 422)
        assert response.json()["error"]["code"] == "validation_error"

    created = await client.post(base, json=item_payload())
    assert_response(created, 201)
    item_url = f"{base}/{created.json()['id']}"

    for payload in ({"title": None}, {"order": None}, {"order": -1}, {"timeSlot": None}):
        response = await client.patch(item_url, json=payload)
        assert_response(response, 422)

    noop = await client.patch(item_url, json={})
    assert_response(noop, 200)
    assert noop.json()["id"] == created.json()["id"]


# ---------------------------------------------------------------------------
# 13. Wire shape and Location header
# ---------------------------------------------------------------------------


async def test_create_response_shape_and_location_header(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    venue = await factories.create_venue(db_session)
    room = await factories.create_room(db_session, venue)
    _, event = await managed_event(client, db_session, clock, venue=venue)
    track = await factories.create_track(db_session, event)
    url = f"/api/v1/events/{event.id}/agenda-items"

    response = await client.post(
        url,
        json=item_payload(
            type="SESSION",
            session={
                "description": "A session",
                "onlineUrl": "https://example.com/live",
                "roomId": str(room.id),
                "trackId": str(track.id),
            },
        ),
    )
    assert_response(response, 201)
    body = response.json()
    assert response.headers["location"] == f"/api/v1/events/{event.id}/agenda-items/{body['id']}"
    assert body["timeSlot"]["timezone"] == event.timezone
    assert set(body["timeSlot"]) == {"startAt", "endAt", "timezone"}
    assert set(body["room"]) == {"id", "name", "floor", "capacity", "mapX", "mapY"}
    assert set(body["track"]) == {"id", "name", "color"}
    for key in ("timeSlot", "onlineUrl", "room", "track", "speakers"):
        assert key in body
    assert "time_slot" not in body
    assert "online_url" not in body

    fetched = await client.get(f"{url}/{body['id']}")
    assert_response(fetched, 200)
    assert fetched.json() == body

    listed = await client.get(url)
    assert_response(listed, 200)
    assert set(listed.json()) == {"items", "total", "limit", "offset"}
    assert listed.json()["items"] == [body]


# ---------------------------------------------------------------------------
# 14. Cancelled events keep reads but block every mutation
# ---------------------------------------------------------------------------


async def test_cancelled_event_blocks_session_and_speaker_mutations(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    _, event = await managed_event(
        client,
        db_session,
        clock,
        status=EventStatus.CANCELLED,
    )
    item, _ = await session_item(db_session, event)
    speaker = await factories.create_speaker(db_session, name="Ada Lovelace")
    base = f"/api/v1/sessions/{item.id}"

    for response in (
        await client.patch(base, json={"description": "Nope"}),
        await client.put(f"{base}/speakers/{speaker.id}", json={"role": "SPEAKER"}),
        await client.delete(f"{base}/speakers/{speaker.id}"),
    ):
        assert_response(response, 409)
        assert response.json()["error"]["code"] == "event_cancelled"

    speakers = await client.get(f"{base}/speakers")
    assert_response(speakers, 200)
    read = await client.get(f"/api/v1/events/{event.id}/agenda-items/{item.id}")
    assert_response(read, 200)
