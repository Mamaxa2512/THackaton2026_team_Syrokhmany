from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.participation.enums import RegistrationStatus
from app.participation.models import AgendaSelection
from app.users.models import User
from tests.factories import (
    create_agenda_item,
    create_agenda_selection,
    create_event,
    create_registration,
    create_user,
)
from tests.utils import assert_response, sign_in

PLAN_START = datetime(2026, 5, 1, 10, 0, tzinfo=UTC)


def selections_url(agenda_item_id: UUID) -> str:
    return f"/api/v1/users/me/agenda-selections/{agenda_item_id}"


def plan_url(event_id: UUID) -> str:
    return f"/api/v1/users/me/agenda-selections?eventId={event_id}"


async def count_selections(session: AsyncSession, user: User) -> int:
    count = await session.scalar(
        select(func.count()).select_from(AgendaSelection).where(AgendaSelection.user_id == user.id)
    )
    return count or 0


@pytest.mark.parametrize(
    "status",
    [None, RegistrationStatus.PENDING, RegistrationStatus.CANCELLED],
)
async def test_add_selection_requires_an_active_registration(
    client: AsyncClient,
    db_session: AsyncSession,
    status: RegistrationStatus | None,
) -> None:
    user = await create_user(db_session)
    event = await create_event(db_session)
    item = await create_agenda_item(db_session, event, start_at=PLAN_START)
    if status is not None:
        await create_registration(db_session, event, user, status=status)
    await sign_in(client, db_session, user)

    response = await client.put(selections_url(item.id))

    assert_response(response, 403)
    assert response.json()["error"]["code"] == "event_registration_required"
    assert await count_selections(db_session, user) == 0


async def test_add_selection_creates_then_returns_the_existing_row(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    user = await create_user(db_session)
    event = await create_event(db_session)
    await create_registration(db_session, event, user)
    item = await create_agenda_item(db_session, event, start_at=PLAN_START, title="Keynote")
    await sign_in(client, db_session, user)
    url = selections_url(item.id)

    first = await client.put(url)

    assert_response(first, 201)
    body = first.json()
    assert UUID(body["id"])
    assert body["eventId"] == str(event.id)
    assert body["agendaItemId"] == str(item.id)
    assert datetime.fromisoformat(body["createdAt"]).tzinfo is not None
    assert body["item"]["id"] == str(item.id)
    assert body["item"]["eventId"] == str(event.id)
    assert body["item"]["title"] == "Keynote"
    assert body["conflicts"] == []
    assert first.headers["location"] == f"/api/v1/users/me/agenda-selections/{item.id}"

    second = await client.put(url)

    assert_response(second, 200)
    assert second.json()["id"] == body["id"]
    assert "location" not in second.headers
    assert await count_selections(db_session, user) == 1


async def test_overlapping_selections_report_each_other(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    user = await create_user(db_session)
    event = await create_event(db_session)
    await create_registration(db_session, event, user)
    first = await create_agenda_item(
        db_session,
        event,
        start_at=PLAN_START,
        end_at=PLAN_START + timedelta(hours=1),
        title="First",
    )
    second = await create_agenda_item(
        db_session,
        event,
        start_at=PLAN_START + timedelta(minutes=30),
        end_at=PLAN_START + timedelta(hours=2),
        title="Second",
        order=1,
    )
    await sign_in(client, db_session, user)

    first_response = await client.put(selections_url(first.id))
    second_response = await client.put(selections_url(second.id))

    assert_response(first_response, 201)
    assert_response(second_response, 201)
    assert first_response.json()["conflicts"] == []
    conflicts = second_response.json()["conflicts"]
    assert [conflict["agendaItemId"] for conflict in conflicts] == [str(first.id)]
    assert conflicts[0]["title"] == "First"
    assert datetime.fromisoformat(conflicts[0]["startAt"]) == PLAN_START

    plan = await client.get(plan_url(event.id))

    assert_response(plan, 200)
    days = plan.json()["days"]
    assert len(days) == 1
    entries = days[0]["items"]
    assert [entry["item"]["title"] for entry in entries] == ["First", "Second"]
    assert [entry["conflicts"][0]["agendaItemId"] for entry in entries] == [
        str(second.id),
        str(first.id),
    ]


async def test_back_to_back_slots_do_not_conflict(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    user = await create_user(db_session)
    event = await create_event(db_session)
    await create_registration(db_session, event, user)
    first = await create_agenda_item(
        db_session,
        event,
        start_at=PLAN_START,
        end_at=PLAN_START + timedelta(hours=1),
        title="First",
    )
    second = await create_agenda_item(
        db_session,
        event,
        start_at=PLAN_START + timedelta(hours=1),
        end_at=PLAN_START + timedelta(hours=2),
        title="Second",
        order=1,
    )
    await sign_in(client, db_session, user)

    assert_response(await client.put(selections_url(first.id)), 201)
    response = await client.put(selections_url(second.id))

    assert_response(response, 201)
    assert response.json()["conflicts"] == []

    plan = await client.get(plan_url(event.id))

    assert_response(plan, 200)
    entries = plan.json()["days"][0]["items"]
    assert [entry["conflicts"] for entry in entries] == [[], []]


async def test_overlapping_slot_in_another_event_is_not_a_conflict(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    user = await create_user(db_session)
    event = await create_event(db_session)
    other_event = await create_event(db_session)
    await create_registration(db_session, event, user)
    await create_registration(db_session, other_event, user)
    item = await create_agenda_item(
        db_session,
        event,
        start_at=PLAN_START,
        end_at=PLAN_START + timedelta(hours=1),
        title="Own event",
    )
    other_item = await create_agenda_item(
        db_session,
        other_event,
        start_at=PLAN_START + timedelta(minutes=15),
        end_at=PLAN_START + timedelta(hours=1),
        title="Other event",
    )
    await sign_in(client, db_session, user)

    assert_response(await client.put(selections_url(other_item.id)), 201)
    response = await client.put(selections_url(item.id))

    assert_response(response, 201)
    assert response.json()["conflicts"] == []

    plan = await client.get(plan_url(event.id))

    assert_response(plan, 200)
    entries = plan.json()["days"][0]["items"]
    assert [entry["item"]["title"] for entry in entries] == ["Own event"]
    assert entries[0]["conflicts"] == []


async def test_unknown_item_is_not_found(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    user = await create_user(db_session)
    await sign_in(client, db_session, user)

    response = await client.put(selections_url(uuid4()))

    assert_response(response, 404)
    assert response.json()["error"]["code"] == "agenda_item_not_found"


async def test_item_of_another_event_requires_registration_for_that_event(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    user = await create_user(db_session)
    event = await create_event(db_session)
    other_event = await create_event(db_session)
    await create_registration(db_session, event, user)
    other_item = await create_agenda_item(db_session, other_event, start_at=PLAN_START)
    await sign_in(client, db_session, user)

    forbidden = await client.put(selections_url(other_item.id))

    assert_response(forbidden, 403)
    assert forbidden.json()["error"]["code"] == "event_registration_required"

    await create_registration(db_session, other_event, user)
    created = await client.put(selections_url(other_item.id))

    assert_response(created, 201)
    assert created.json()["eventId"] == str(other_event.id)


async def test_plan_groups_by_event_timezone(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    user = await create_user(db_session)
    event = await create_event(
        db_session,
        timezone="Europe/Berlin",
        start_at=datetime(2026, 5, 1, 9, 0, tzinfo=UTC),
        end_at=datetime(2026, 5, 2, 23, 0, tzinfo=UTC),
    )
    await create_registration(db_session, event, user)
    early_start = datetime(2026, 5, 1, 10, 0, tzinfo=UTC)
    late_start = datetime(2026, 5, 1, 22, 30, tzinfo=UTC)
    early = await create_agenda_item(
        db_session,
        event,
        start_at=early_start,
        end_at=early_start + timedelta(hours=1),
        title="Early",
    )
    late = await create_agenda_item(
        db_session,
        event,
        start_at=late_start,
        end_at=late_start + timedelta(hours=1),
        title="Late",
        order=1,
    )
    await create_agenda_selection(db_session, user, late)
    await create_agenda_selection(db_session, user, early)
    await sign_in(client, db_session, user)

    response = await client.get(plan_url(event.id))

    assert_response(response, 200)
    body = response.json()
    assert body["eventId"] == str(event.id)
    assert body["timezone"] == "Europe/Berlin"
    assert [day["date"] for day in body["days"]] == ["2026-05-01", "2026-05-02"]
    assert [entry["item"]["title"] for entry in body["days"][0]["items"]] == ["Early"]
    assert [entry["item"]["title"] for entry in body["days"][1]["items"]] == ["Late"]

    late_start_at = body["days"][1]["items"][0]["item"]["timeSlot"]["startAt"]
    assert datetime.fromisoformat(late_start_at).astimezone(UTC) == late_start


async def test_plan_requires_a_registration(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    user = await create_user(db_session)
    event = await create_event(db_session)
    await sign_in(client, db_session, user)

    response = await client.get(plan_url(event.id))

    assert_response(response, 403)
    assert response.json()["error"]["code"] == "event_registration_required"


async def test_plan_for_unknown_event_is_not_found(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    user = await create_user(db_session)
    await sign_in(client, db_session, user)

    response = await client.get(plan_url(uuid4()))

    assert_response(response, 404)
    assert response.json()["error"]["code"] == "event_not_found"


async def test_plan_without_selections_has_no_days(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    user = await create_user(db_session)
    event = await create_event(db_session)
    await create_registration(db_session, event, user)
    await create_agenda_item(db_session, event, start_at=PLAN_START)
    await sign_in(client, db_session, user)

    response = await client.get(plan_url(event.id))

    assert_response(response, 200)
    assert response.json() == {
        "eventId": str(event.id),
        "timezone": event.timezone,
        "days": [],
    }


async def test_remove_selection_is_idempotent_and_only_touches_the_current_user(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    user = await create_user(db_session)
    other = await create_user(db_session, email="grace@example.com")
    event = await create_event(db_session)
    item = await create_agenda_item(db_session, event, start_at=PLAN_START)
    await create_agenda_selection(db_session, user, item)
    await create_agenda_selection(db_session, other, item)
    await sign_in(client, db_session, user)

    first = await client.delete(selections_url(item.id))

    assert_response(first, 204)
    assert await count_selections(db_session, user) == 0
    assert await count_selections(db_session, other) == 1

    second = await client.delete(selections_url(item.id))

    assert_response(second, 204)
    assert await count_selections(db_session, other) == 1


async def test_plan_endpoints_require_authentication(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    event = await create_event(db_session)
    item = await create_agenda_item(db_session, event, start_at=PLAN_START)

    assert_response(await client.put(selections_url(item.id)), 401)
    assert_response(await client.delete(selections_url(item.id)), 401)
    assert_response(await client.get(plan_url(event.id)), 401)


async def test_plan_only_contains_the_current_users_selections(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    user = await create_user(db_session)
    other = await create_user(db_session, email="grace@example.com")
    event = await create_event(db_session)
    await create_registration(db_session, event, user)
    await create_registration(db_session, event, other)
    mine = await create_agenda_item(db_session, event, start_at=PLAN_START, title="Mine")
    theirs = await create_agenda_item(
        db_session,
        event,
        start_at=PLAN_START + timedelta(hours=2),
        end_at=PLAN_START + timedelta(hours=3),
        title="Theirs",
        order=1,
    )
    await create_agenda_selection(db_session, user, mine)
    await create_agenda_selection(db_session, other, theirs)
    await sign_in(client, db_session, user)

    response = await client.get(plan_url(event.id))

    assert_response(response, 200)
    entries = response.json()["days"][0]["items"]
    assert [entry["item"]["title"] for entry in entries] == ["Mine"]
