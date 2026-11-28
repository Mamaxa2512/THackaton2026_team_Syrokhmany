"""Independent edge and regression tests for the personal plan (issue #96).

These cover the guarantees that are easy to lose when the happy path is
already green: concurrent duplicate adds, registration statuses, the
half-open interval matrix, conflict isolation, timezone/DST grouping,
deterministic ordering, idempotency details, cross-event access and the
wire/OpenAPI contract.
"""

import asyncio
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agenda.models import AgendaItem, TimeSlot
from app.db.session import get_engine, get_sessionmaker
from app.events.models import Event
from app.organizers.models import Organizer, OrganizerMembership
from app.participation.enums import RegistrationStatus
from app.participation.models import AgendaSelection, EventRegistration
from app.participation.repository import ParticipationRepository
from app.participation.service import ParticipationService
from app.users.models import User
from app.users.schemas import UserRead
from tests.factories import (
    create_agenda_item,
    create_agenda_selection,
    create_event,
    create_registration,
    create_user,
)
from tests.utils import assert_response, sign_in

PLAN_START = datetime(2026, 5, 1, 10, 0, tzinfo=UTC)


def selection_url(agenda_item_id: UUID) -> str:
    return f"/api/v1/users/me/agenda-selections/{agenda_item_id}"


def plan_url(event_id: UUID) -> str:
    return f"/api/v1/users/me/agenda-selections?eventId={event_id}"


async def count_selections(session: AsyncSession, user_id: UUID) -> int:
    count = await session.scalar(
        select(func.count()).select_from(AgendaSelection).where(AgendaSelection.user_id == user_id)
    )
    return count or 0


def assert_error_envelope(response, code: str) -> None:
    body = response.json()
    assert set(body) == {"error"}
    assert set(body["error"]) == {"code", "message"}
    assert body["error"]["code"] == code
    assert body["error"]["message"]


async def test_concurrent_duplicate_put_inserts_exactly_one_row(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Two sessions that both pass the pre-check must not produce a 500.

    The unique `(user_id, agenda_item_id)` constraint is the real arbiter.
    Both service calls are seeded in the committed database because the
    request-scoped test transaction is invisible to independent sessions.
    """
    sessionmaker = get_sessionmaker()
    email = f"race-{uuid4().hex}@example.com"
    event_id: UUID | None = None
    item_id: UUID | None = None
    attendee_id: UUID | None = None
    creator_id: UUID | None = None
    organizer_id: UUID | None = None
    user: UserRead | None = None

    session_a = sessionmaker()
    session_b = sessionmaker()
    try:
        async with sessionmaker() as setup:
            attendee = await create_user(setup, email=email)
            event = await create_event(setup, slug=f"race-{uuid4().hex[:8]}")
            item = await create_agenda_item(
                setup,
                event,
                start_at=PLAN_START,
                end_at=PLAN_START + timedelta(hours=1),
            )
            await create_registration(setup, event, attendee)
            await setup.commit()
            event_id = event.id
            item_id = item.id
            attendee_id = attendee.id
            creator_id = event.created_by_id
            organizer_id = event.organizer_id
            user = UserRead.model_validate(attendee)

        assert event_id is not None
        assert item_id is not None
        assert user is not None

        original_get_selection = ParticipationRepository.get_selection
        barrier = asyncio.Barrier(2)

        async def synchronized_get_selection(
            self: ParticipationRepository,
            *,
            user_id: UUID,
            agenda_item_id: UUID,
        ) -> AgendaSelection | None:
            selection = await original_get_selection(
                self,
                user_id=user_id,
                agenda_item_id=agenda_item_id,
            )
            if selection is None:
                # Both sessions only continue once both saw an empty plan.
                await barrier.wait()
            return selection

        monkeypatch.setattr(
            ParticipationRepository,
            "get_selection",
            synchronized_get_selection,
        )

        async def attempt(session: AsyncSession):
            result = await ParticipationService(session).add_plan_item(
                user=user,
                agenda_item_id=item_id,
            )
            await session.commit()
            return result

        tasks = [
            asyncio.create_task(attempt(session_a)),
            asyncio.create_task(attempt(session_b)),
        ]
        results = await asyncio.wait_for(asyncio.gather(*tasks), timeout=20)

        assert sorted(result.created for result in results) == [False, True]
        async with sessionmaker() as check:
            rows = (
                await check.scalars(
                    select(AgendaSelection).where(
                        AgendaSelection.user_id == attendee_id,
                        AgendaSelection.agenda_item_id == item_id,
                    )
                )
            ).all()
            assert len(rows) == 1, "the unique constraint must leave exactly one row"
            assert {result.selection.id for result in results} == {rows[0].id}
            assert await count_selections(check, attendee_id) == 1
    finally:
        for session in (session_a, session_b):
            await session.rollback()
            await session.close()
        if None not in (event_id, item_id, attendee_id, creator_id, organizer_id):
            async with sessionmaker() as cleanup:
                await cleanup.execute(
                    delete(AgendaSelection).where(AgendaSelection.user_id == attendee_id)
                )
                await cleanup.execute(
                    delete(EventRegistration).where(EventRegistration.event_id == event_id)
                )
                await cleanup.execute(delete(AgendaItem).where(AgendaItem.event_id == event_id))
                await cleanup.execute(delete(Event).where(Event.id == event_id))
                await cleanup.execute(
                    delete(OrganizerMembership).where(
                        OrganizerMembership.organizer_id == organizer_id
                    )
                )
                await cleanup.execute(delete(Organizer).where(Organizer.id == organizer_id))
                await cleanup.execute(delete(User).where(User.id.in_([attendee_id, creator_id])))
                await cleanup.commit()
        await get_engine().dispose()
        get_engine.cache_clear()


async def test_attended_registration_allows_put_and_get(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    user = await create_user(db_session)
    event = await create_event(db_session)
    item = await create_agenda_item(db_session, event, start_at=PLAN_START)
    await create_registration(
        db_session,
        event,
        user,
        status=RegistrationStatus.ATTENDED,
    )
    await sign_in(client, db_session, user)

    created = await client.put(selection_url(item.id))

    assert_response(created, 201)
    assert created.json()["agendaItemId"] == str(item.id)

    plan = await client.get(plan_url(event.id))

    assert_response(plan, 200)
    items = plan.json()["days"][0]["items"]
    assert [entry["item"]["id"] for entry in items] == [str(item.id)]


@pytest.mark.parametrize(
    "status",
    [RegistrationStatus.PENDING, RegistrationStatus.CANCELLED],
    ids=["pending", "cancelled"],
)
async def test_inactive_registration_blocks_put_and_get(
    client: AsyncClient,
    db_session: AsyncSession,
    status: RegistrationStatus,
) -> None:
    user = await create_user(db_session)
    event = await create_event(db_session)
    item = await create_agenda_item(db_session, event, start_at=PLAN_START)
    await create_registration(db_session, event, user, status=status)
    await sign_in(client, db_session, user)

    created = await client.put(selection_url(item.id))
    assert_response(created, 403)
    assert_error_envelope(created, "event_registration_required")
    assert await count_selections(db_session, user.id) == 0

    plan = await client.get(plan_url(event.id))
    assert_response(plan, 403)
    assert_error_envelope(plan, "event_registration_required")


async def test_cancelled_registration_still_allows_delete_but_blocks_get(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    user = await create_user(db_session)
    event = await create_event(db_session)
    item = await create_agenda_item(db_session, event, start_at=PLAN_START)
    await create_registration(
        db_session,
        event,
        user,
        status=RegistrationStatus.CANCELLED,
    )
    await create_agenda_selection(db_session, user, item)
    await sign_in(client, db_session, user)

    removed = await client.delete(selection_url(item.id))

    assert_response(removed, 204)
    assert await count_selections(db_session, user.id) == 0

    plan = await client.get(plan_url(event.id))

    assert_response(plan, 403)
    assert_error_envelope(plan, "event_registration_required")


@pytest.mark.parametrize(
    ("first_bounds", "second_bounds", "overlap"),
    [
        ((0, 60), (0, 60), True),
        ((0, 120), (30, 60), True),
        ((0, 60), (30, 90), True),
        ((0, 60), (60, 120), False),
        ((0, 60), (0, 90), True),
    ],
    ids=["identical", "contained", "partial", "back-to-back", "same-start"],
)
async def test_interval_matrix_reports_symmetric_conflicts(
    client: AsyncClient,
    db_session: AsyncSession,
    first_bounds: tuple[int, int],
    second_bounds: tuple[int, int],
    overlap: bool,
) -> None:
    user = await create_user(db_session)
    event = await create_event(db_session)
    await create_registration(db_session, event, user)
    first = await create_agenda_item(
        db_session,
        event,
        start_at=PLAN_START + timedelta(minutes=first_bounds[0]),
        end_at=PLAN_START + timedelta(minutes=first_bounds[1]),
        title="First",
        order=0,
    )
    second = await create_agenda_item(
        db_session,
        event,
        start_at=PLAN_START + timedelta(minutes=second_bounds[0]),
        end_at=PLAN_START + timedelta(minutes=second_bounds[1]),
        title="Second",
        order=1,
    )
    await sign_in(client, db_session, user)

    first_response = await client.put(selection_url(first.id))
    second_response = await client.put(selection_url(second.id))

    assert_response(first_response, 201)
    assert_response(second_response, 201)
    assert await count_selections(db_session, user.id) == 2

    expected_second_conflicts = {str(first.id)} if overlap else set()
    assert {
        conflict["agendaItemId"] for conflict in second_response.json()["conflicts"]
    } == expected_second_conflicts

    plan = await client.get(plan_url(event.id))

    assert_response(plan, 200)
    entries = {entry["item"]["id"]: entry for entry in plan.json()["days"][0]["items"]}
    assert set(entries) == {str(first.id), str(second.id)}
    expected = {str(first.id): {str(second.id)}, str(second.id): {str(first.id)}}
    for item_id, conflicts in expected.items():
        actual = {conflict["agendaItemId"] for conflict in entries[item_id]["conflicts"]}
        assert actual == (conflicts if overlap else set())

    # Re-adding an existing slot still reports the same symmetric clashes.
    replayed = await client.put(selection_url(first.id))
    assert_response(replayed, 200)
    replayed_conflicts = {conflict["agendaItemId"] for conflict in replayed.json()["conflicts"]}
    assert replayed_conflicts == (expected[str(first.id)] if overlap else set())


async def test_conflicts_ignore_other_users_and_other_events(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    user = await create_user(db_session)
    other = await create_user(db_session, email="grace@example.com")
    event = await create_event(db_session)
    other_event = await create_event(db_session)
    await create_registration(db_session, event, user)
    await create_registration(db_session, event, other)
    await create_registration(db_session, other_event, user)

    mine = await create_agenda_item(
        db_session,
        event,
        start_at=PLAN_START,
        end_at=PLAN_START + timedelta(hours=1),
        title="Mine",
    )
    theirs = await create_agenda_item(
        db_session,
        event,
        start_at=PLAN_START + timedelta(minutes=15),
        end_at=PLAN_START + timedelta(minutes=45),
        title="Theirs",
        order=1,
    )
    elsewhere = await create_agenda_item(
        db_session,
        other_event,
        start_at=PLAN_START + timedelta(minutes=10),
        end_at=PLAN_START + timedelta(minutes=50),
        title="Elsewhere",
    )
    await create_agenda_selection(db_session, other, theirs)
    await create_agenda_selection(db_session, user, elsewhere)
    await sign_in(client, db_session, user)

    created = await client.put(selection_url(mine.id))

    assert_response(created, 201)
    assert created.json()["conflicts"] == []

    plan = await client.get(plan_url(event.id))

    assert_response(plan, 200)
    items = plan.json()["days"][0]["items"]
    assert [entry["item"]["id"] for entry in items] == [str(mine.id)]
    assert items[0]["conflicts"] == []
    assert await count_selections(db_session, other.id) == 1


async def test_spring_dst_groups_by_event_timezone_and_keeps_utc_instants(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    event = await create_event(
        db_session,
        timezone="Europe/Berlin",
        start_at=datetime(2026, 3, 27, 0, 0, tzinfo=UTC),
        end_at=datetime(2026, 3, 31, 0, 0, tzinfo=UTC),
    )
    user = await create_user(db_session)
    await create_registration(db_session, event, user)

    instants = [
        datetime(2026, 3, 28, 22, 30, tzinfo=UTC),
        datetime(2026, 3, 29, 0, 30, tzinfo=UTC),
        datetime(2026, 3, 29, 1, 30, tzinfo=UTC),
        datetime(2026, 3, 29, 22, 30, tzinfo=UTC),
    ]
    items = []
    for index, start_at in enumerate(instants):
        item = await create_agenda_item(
            db_session,
            event,
            start_at=start_at,
            end_at=start_at + timedelta(hours=1),
            title=f"Slot {index}",
            order=index,
        )
        await create_agenda_selection(db_session, user, item)
        items.append(item)
    await sign_in(client, db_session, user)

    response = await client.get(plan_url(event.id))

    assert_response(response, 200)
    body = response.json()
    assert body["timezone"] == "Europe/Berlin"
    assert [day["date"] for day in body["days"]] == [
        "2026-03-28",
        "2026-03-29",
        "2026-03-30",
    ]
    assert [entry["item"]["id"] for entry in body["days"][1]["items"]] == [
        str(items[1].id),
        str(items[2].id),
    ]

    grouped = {
        entry["item"]["id"]: entry["item"]["timeSlot"]["startAt"]
        for day in body["days"]
        for entry in day["items"]
    }
    for item, start_at in zip(items, instants, strict=True):
        parsed = datetime.fromisoformat(grouped[str(item.id)]).astimezone(UTC)
        assert parsed == start_at


async def test_time_slot_timezone_does_not_override_event_timezone(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    event = await create_event(
        db_session,
        timezone="Europe/Berlin",
        start_at=datetime(2026, 4, 30, 0, 0, tzinfo=UTC),
        end_at=datetime(2026, 5, 2, 0, 0, tzinfo=UTC),
    )
    user = await create_user(db_session)
    await create_registration(db_session, event, user)
    # Berlin sees 04:30 on 1 May; New York sees 22:30 on 30 April.
    start_at = datetime(2026, 5, 1, 2, 30, tzinfo=UTC)
    item = await create_agenda_item(
        db_session,
        event,
        start_at=start_at,
        end_at=start_at + timedelta(hours=1),
    )
    slot = await db_session.scalar(select(TimeSlot).where(TimeSlot.agenda_item_id == item.id))
    assert slot is not None
    slot.timezone = "America/New_York"
    await db_session.flush()
    await create_agenda_selection(db_session, user, item)
    await sign_in(client, db_session, user)

    response = await client.get(plan_url(event.id))

    assert_response(response, 200)
    body = response.json()
    assert body["timezone"] == "Europe/Berlin"
    assert [day["date"] for day in body["days"]] == ["2026-05-01"]
    entry = body["days"][0]["items"][0]
    assert entry["item"]["timeSlot"]["timezone"] == "America/New_York"
    parsed = datetime.fromisoformat(entry["item"]["timeSlot"]["startAt"]).astimezone(UTC)
    assert parsed == start_at


async def test_ordering_ties_use_agenda_item_id_and_days_ascend(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    user = await create_user(db_session)
    event = await create_event(db_session)
    await create_registration(db_session, event, user)
    tie_a = await create_agenda_item(
        db_session,
        event,
        start_at=PLAN_START,
        end_at=PLAN_START + timedelta(hours=1),
        title="Same title",
        order=0,
    )
    tie_b = await create_agenda_item(
        db_session,
        event,
        start_at=PLAN_START,
        end_at=PLAN_START + timedelta(hours=1),
        title="Same title",
        order=1,
    )
    next_day = await create_agenda_item(
        db_session,
        event,
        start_at=PLAN_START + timedelta(days=1),
        end_at=PLAN_START + timedelta(days=1, hours=1),
        title="Next day",
        order=2,
    )
    for item in (tie_b, tie_a, next_day):
        await create_agenda_selection(db_session, user, item)
    await sign_in(client, db_session, user)

    response = await client.get(plan_url(event.id))

    assert_response(response, 200)
    days = response.json()["days"]
    assert [day["date"] for day in days] == ["2026-05-01", "2026-05-02"]
    expected_tie_order = [str(item_id) for item_id in sorted([tie_a.id, tie_b.id])]
    assert [entry["item"]["id"] for entry in days[0]["items"]] == expected_tie_order
    assert [entry["item"]["id"] for entry in days[1]["items"]] == [str(next_day.id)]


async def test_created_selection_has_location_and_repeat_keeps_id_and_created_at(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    user = await create_user(db_session)
    event = await create_event(db_session)
    await create_registration(db_session, event, user)
    item = await create_agenda_item(db_session, event, start_at=PLAN_START)
    await sign_in(client, db_session, user)

    first = await client.put(selection_url(item.id))
    second = await client.put(selection_url(item.id))

    assert_response(first, 201)
    assert_response(second, 200)
    assert first.headers["location"] == f"/api/v1/users/me/agenda-selections/{item.id}"
    assert "location" not in second.headers
    assert second.json()["id"] == first.json()["id"]
    assert second.json()["createdAt"] == first.json()["createdAt"]
    assert await count_selections(db_session, user.id) == 1


async def test_repeated_delete_only_removes_the_current_users_row(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    user = await create_user(db_session)
    other = await create_user(db_session, email="grace@example.com")
    event = await create_event(db_session)
    item = await create_agenda_item(db_session, event, start_at=PLAN_START)
    await create_agenda_selection(db_session, other, item)
    await sign_in(client, db_session, user)
    await create_registration(db_session, event, user)

    assert_response(await client.put(selection_url(item.id)), 201)
    assert await count_selections(db_session, user.id) == 1

    assert_response(await client.delete(selection_url(item.id)), 204)
    assert_response(await client.delete(selection_url(item.id)), 204)
    assert await count_selections(db_session, user.id) == 0
    assert await count_selections(db_session, other.id) == 1


async def test_cross_event_item_needs_that_registration_and_stays_out_of_the_plan(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    user = await create_user(db_session)
    event = await create_event(db_session)
    other_event = await create_event(db_session)
    await create_registration(db_session, event, user)
    mine = await create_agenda_item(
        db_session,
        event,
        start_at=PLAN_START,
        title="Mine",
    )
    elsewhere = await create_agenda_item(
        db_session,
        other_event,
        start_at=PLAN_START,
        title="Elsewhere",
    )
    await sign_in(client, db_session, user)

    forbidden = await client.put(selection_url(elsewhere.id))

    assert_response(forbidden, 403)
    assert_error_envelope(forbidden, "event_registration_required")

    # The current user has a selection for another event only: event A's
    # plan is empty and must not leak the cross-event selection.
    empty_plan = await client.get(plan_url(event.id))
    assert_response(empty_plan, 200)
    assert empty_plan.json()["days"] == []

    await create_registration(db_session, other_event, user)
    created = await client.put(selection_url(elsewhere.id))

    assert_response(created, 201)
    assert created.json()["eventId"] == str(other_event.id)

    own = await client.put(selection_url(mine.id))

    assert_response(own, 201)
    plan = await client.get(plan_url(event.id))

    assert_response(plan, 200)
    entries = plan.json()["days"][0]["items"]
    assert [entry["item"]["id"] for entry in entries] == [str(mine.id)]

    unknown = await client.put(selection_url(uuid4()))

    assert_response(unknown, 404)
    assert_error_envelope(unknown, "agenda_item_not_found")


async def test_public_event_detail_exposes_event_id_without_breaking_fields(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    event = await create_event(db_session, slug=f"public-{uuid4().hex[:8]}")
    first = await create_agenda_item(
        db_session,
        event,
        start_at=PLAN_START,
        title="Opening",
    )
    second = await create_agenda_item(
        db_session,
        event,
        start_at=PLAN_START + timedelta(hours=2),
        end_at=PLAN_START + timedelta(hours=3),
        title="Closing",
        order=1,
    )

    response = await client.get(f"/api/v1/events/{event.slug}")

    assert_response(response, 200)
    body = response.json()
    assert body["slug"] == event.slug
    agenda = body["agenda"]
    assert [entry["id"] for entry in agenda] == [str(first.id), str(second.id)]
    assert [entry["eventId"] for entry in agenda] == [str(event.id), str(event.id)]
    for entry in agenda:
        assert {"id", "eventId", "title", "type", "order", "timeSlot"} <= set(entry)
        assert {"startAt", "endAt", "timezone"} <= set(entry["timeSlot"])


async def test_all_plan_endpoints_require_authentication(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    event = await create_event(db_session)
    item = await create_agenda_item(db_session, event, start_at=PLAN_START)

    for response in (
        await client.put(selection_url(item.id)),
        await client.delete(selection_url(item.id)),
        await client.get(plan_url(event.id)),
    ):
        assert_response(response, 401)
        assert_error_envelope(response, "unauthenticated")


async def test_plan_for_unknown_event_is_not_found(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    user = await create_user(db_session)
    await sign_in(client, db_session, user)

    response = await client.get(plan_url(uuid4()))

    assert_response(response, 404)
    assert_error_envelope(response, "event_not_found")


async def test_plan_without_event_id_is_a_validation_error(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    user = await create_user(db_session)
    await sign_in(client, db_session, user)

    response = await client.get("/api/v1/users/me/agenda-selections")

    assert_response(response, 422)
    assert_error_envelope(response, "validation_error")


async def test_delete_with_non_uuid_path_is_a_validation_error(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    user = await create_user(db_session)
    await sign_in(client, db_session, user)

    response = await client.delete("/api/v1/users/me/agenda-selections/not-a-uuid")

    assert_response(response, 422)
    assert_error_envelope(response, "validation_error")


async def test_openapi_documents_the_plan_wire_contract(
    client: AsyncClient,
) -> None:
    spec = (await client.get("/openapi.json")).json()
    selection_path = spec["paths"]["/api/v1/users/me/agenda-selections/{agenda_item_id}"]
    put_responses = selection_path["put"]["responses"]

    assert {"200", "201"} <= set(put_responses)
    for status_code in ("200", "201"):
        schema = put_responses[status_code]["content"]["application/json"]["schema"]
        assert schema["$ref"].endswith("/AgendaSelectionRead")

    assert "204" in selection_path["delete"]["responses"]

    plan_responses = spec["paths"]["/api/v1/users/me/agenda-selections"]["get"]["responses"]
    plan_schema = plan_responses["200"]["content"]["application/json"]["schema"]
    assert plan_schema["$ref"].endswith("/AgendaPlanRead")

    agenda_item_schema = spec["components"]["schemas"]["AgendaItemRead"]
    assert "eventId" in agenda_item_schema["properties"]
    selection_schema = spec["components"]["schemas"]["AgendaSelectionRead"]
    assert {"id", "eventId", "agendaItemId", "createdAt", "item", "conflicts"} <= set(
        selection_schema["properties"]
    )
