"""Independent edge and regression tests for staff tasks (issue #104).

These tests live next to the implementation suite on purpose: they probe the
permission matrix, assignment rules, status transitions, pagination, cascades
and the public wire shape without reusing the implementation test helpers.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import pytest
from httpx import AsyncClient, Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.events.enums import EventStatus
from app.events.models import Event
from app.organizers.enums import EventRole, OrganizerRole
from app.organizers.models import Organizer
from app.tasks.enums import TaskStatus
from app.tasks.models import Task
from app.users.models import User, UserStatus
from tests import factories
from tests.helpers import add_member, authenticate, create_team, login
from tests.support import FrozenClock
from tests.utils import assert_response

TASK_FIELDS = {
    "id",
    "eventId",
    "title",
    "description",
    "status",
    "priority",
    "dueAt",
    "assigneeId",
    "createdById",
    "agendaItemId",
    "createdAt",
    "completedAt",
}

DUE = datetime(2026, 5, 1, 9, tzinfo=UTC)


def task_payload(**overrides: Any) -> dict[str, Any]:
    values: dict[str, Any] = {
        "title": "Edge task",
        "description": "Edge description",
        "priority": "NORMAL",
    }
    values.update(overrides)
    return values


def collection_url(event: Event) -> str:
    return f"/api/v1/events/{event.id}/tasks"


def item_url(event: Event, task_id: Any) -> str:
    return f"{collection_url(event)}/{task_id}"


def parse_instant(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def assert_aware(value: str) -> datetime:
    parsed = parse_instant(value)
    assert parsed.tzinfo is not None
    assert parsed.utcoffset() is not None
    return parsed


def assert_error(response: Response, status_code: int, code: str) -> None:
    assert_response(response, status_code)
    assert response.json()["error"]["code"] == code


async def owned_event(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
    **overrides: Any,
) -> tuple[User, Organizer, Event]:
    """A team created through the API, with one signed-in owner and an event."""
    owner = await login(client, db_session, clock)
    organizer_id = await create_team(client)
    organizer = await db_session.get(Organizer, organizer_id)
    assert organizer is not None
    event = await factories.create_event(
        db_session,
        organizer=organizer,
        created_by=owner,
        **overrides,
    )
    return owner, organizer, event


async def add_organizer_member(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
    organizer: Organizer,
    role: OrganizerRole,
) -> User:
    user = await login(client, db_session, clock)
    await add_member(db_session, organizer.id, user, role)
    return user


async def add_event_staff(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
    event: Event,
    role: EventRole,
) -> User:
    user = await login(client, db_session, clock)
    await factories.create_event_staff(db_session, event, user, role=role)
    return user


# ---------------------------------------------------------------------------
# 1. Permission matrix
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "role",
    [OrganizerRole.OWNER, OrganizerRole.ADMIN, OrganizerRole.MANAGER],
)
async def test_organizer_managers_can_create_assign_and_update_every_field(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
    role: OrganizerRole,
) -> None:
    _, organizer, event = await owned_event(client, db_session, clock)
    actor = await add_organizer_member(client, db_session, clock, organizer, role)
    first = await factories.create_user(
        db_session,
        email=f"first-{uuid4().hex[:8]}@example.com",
    )
    second = await factories.create_user(
        db_session,
        email=f"second-{uuid4().hex[:8]}@example.com",
    )
    agenda_item = await factories.create_agenda_item(db_session, event)

    created = await client.post(
        collection_url(event),
        json=task_payload(
            assigneeId=str(first.id),
            agendaItemId=str(agenda_item.id),
            dueAt="2026-05-01T09:00:00Z",
        ),
    )
    assert_response(created, 201)
    task_id = created.json()["id"]

    updated = await client.patch(
        item_url(event, task_id),
        json={
            "title": f"Managed by {role.value}",
            "description": "Updated description",
            "status": "IN_PROGRESS",
            "priority": "URGENT",
            "dueAt": "2026-05-02T10:00:00+02:00",
            "assigneeId": str(second.id),
            "agendaItemId": str(agenda_item.id),
        },
    )
    assert_response(updated, 200)
    body = updated.json()
    assert body["title"] == f"Managed by {role.value}"
    assert body["description"] == "Updated description"
    assert body["status"] == "IN_PROGRESS"
    assert body["priority"] == "URGENT"
    assert parse_instant(body["dueAt"]) == datetime(2026, 5, 2, 8, tzinfo=UTC)
    assert body["assigneeId"] == str(second.id)
    assert body["createdById"] == str(actor.id)
    assert body["agendaItemId"] == str(agenda_item.id)
    assert body["completedAt"] is None

    listed = await client.get(collection_url(event))
    assert_response(listed, 200)
    assert listed.json()["total"] == 1
    assert listed.json()["items"] == [body]

    fetched = await client.get(item_url(event, task_id))
    assert_response(fetched, 200)
    assert fetched.json() == body


async def test_organizer_member_can_read_but_cannot_create_or_update(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    owner, organizer, event = await owned_event(client, db_session, clock)
    task = await factories.create_task(db_session, event, created_by=owner)
    await add_organizer_member(
        client,
        db_session,
        clock,
        organizer,
        OrganizerRole.MEMBER,
    )

    listed = await client.get(collection_url(event))
    assert_response(listed, 200)
    assert listed.json()["total"] == 1

    fetched = await client.get(item_url(event, task.id))
    assert_response(fetched, 200)

    created = await client.post(collection_url(event), json=task_payload())
    assert_error(created, 403, "task_access_denied")

    renamed = await client.patch(item_url(event, task.id), json={"title": "Nope"})
    assert_error(renamed, 403, "task_access_denied")

    moved = await client.patch(
        item_url(event, task.id),
        json={"status": TaskStatus.IN_PROGRESS.value},
    )
    assert_error(moved, 403, "task_access_denied")


async def test_event_lead_can_manage_tasks(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    owner, _, event = await owned_event(client, db_session, clock)
    lead = await add_event_staff(client, db_session, clock, event, EventRole.LEAD)
    assignee = await factories.create_user(
        db_session,
        email=f"assignee-{uuid4().hex[:8]}@example.com",
    )

    created = await client.post(
        collection_url(event),
        json=task_payload(assigneeId=str(assignee.id)),
    )
    assert_response(created, 201)
    assert created.json()["createdById"] == str(lead.id)
    task_id = created.json()["id"]

    updated = await client.patch(
        item_url(event, task_id),
        json={"title": "Lead edit", "assigneeId": str(assignee.id)},
    )
    assert_response(updated, 200)
    assert updated.json()["title"] == "Lead edit"
    assert updated.json()["assigneeId"] == str(assignee.id)

    fetched = await client.get(item_url(event, task_id))
    assert_response(fetched, 200)

    # The task creator is still the organizer owner, not the lead.
    assert owner.id != lead.id


@pytest.mark.parametrize("role", [EventRole.STAFF, EventRole.VOLUNTEER])
async def test_event_staff_and_volunteer_read_but_cannot_write(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
    role: EventRole,
) -> None:
    owner, _, event = await owned_event(client, db_session, clock)
    task = await factories.create_task(db_session, event, created_by=owner)
    await add_event_staff(client, db_session, clock, event, role)

    listed = await client.get(collection_url(event))
    assert_response(listed, 200)
    assert listed.json()["total"] == 1

    fetched = await client.get(item_url(event, task.id))
    assert_response(fetched, 200)

    created = await client.post(collection_url(event), json=task_payload())
    assert_error(created, 403, "task_access_denied")

    updated = await client.patch(item_url(event, task.id), json={"title": "Nope"})
    assert_error(updated, 403, "task_access_denied")


async def test_speaker_only_has_no_task_access(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    owner, _, event = await owned_event(client, db_session, clock)
    task = await factories.create_task(db_session, event, created_by=owner)
    await add_event_staff(client, db_session, clock, event, EventRole.SPEAKER)

    listed = await client.get(collection_url(event))
    assert_error(listed, 403, "task_access_denied")

    fetched = await client.get(item_url(event, task.id))
    assert_error(fetched, 403, "task_access_denied")

    created = await client.post(collection_url(event), json=task_payload())
    assert_error(created, 403, "task_access_denied")

    updated = await client.patch(item_url(event, task.id), json={"title": "Nope"})
    assert_error(updated, 403, "task_access_denied")


async def test_foreign_team_owner_is_forbidden(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    owner, _, event = await owned_event(client, db_session, clock)
    task = await factories.create_task(db_session, event, created_by=owner)
    await login(client, db_session, clock)
    await create_team(client)  # A different team, owned by the signed-in user.

    listed = await client.get(collection_url(event))
    assert_error(listed, 403, "task_access_denied")

    fetched = await client.get(item_url(event, task.id))
    assert_error(fetched, 403, "task_access_denied")

    created = await client.post(collection_url(event), json=task_payload())
    assert_error(created, 403, "task_access_denied")

    updated = await client.patch(item_url(event, task.id), json={"title": "Nope"})
    assert_error(updated, 403, "task_access_denied")


async def test_unauthenticated_requests_are_rejected(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    owner, _, event = await owned_event(client, db_session, clock)
    task = await factories.create_task(db_session, event, created_by=owner)
    client.cookies.clear()

    for response in (
        await client.get(collection_url(event)),
        await client.get(item_url(event, task.id)),
        await client.post(collection_url(event), json=task_payload()),
        await client.patch(
            item_url(event, task.id),
            json={"status": TaskStatus.IN_PROGRESS.value},
        ),
    ):
        assert_error(response, 401, "unauthenticated")


async def test_inactive_user_is_rejected_on_every_endpoint(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    owner, _, event = await owned_event(client, db_session, clock)
    task = await factories.create_task(db_session, event, created_by=owner)
    await login(client, db_session, clock, status=UserStatus.PENDING)

    for response in (
        await client.get(collection_url(event)),
        await client.get(item_url(event, task.id)),
        await client.post(collection_url(event), json=task_payload()),
        await client.patch(
            item_url(event, task.id),
            json={"status": TaskStatus.IN_PROGRESS.value},
        ),
    ):
        assert_error(response, 403, "inactive_user")


# ---------------------------------------------------------------------------
# 2. Assignee-only status changes
# ---------------------------------------------------------------------------


async def test_assignee_status_only_is_allowed_but_mixed_update_is_denied(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    owner, _, event = await owned_event(client, db_session, clock)
    assignee = await add_event_staff(client, db_session, clock, event, EventRole.STAFF)
    task = await factories.create_task(
        db_session,
        event,
        created_by=owner,
        assignee=assignee,
    )

    started = await client.patch(
        item_url(event, task.id),
        json={"status": TaskStatus.IN_PROGRESS.value},
    )
    assert_response(started, 200)
    assert started.json()["status"] == TaskStatus.IN_PROGRESS.value

    mixed = await client.patch(
        item_url(event, task.id),
        json={"status": TaskStatus.DONE.value, "title": "Mixed update"},
    )
    assert_error(mixed, 403, "task_access_denied")

    fetched = await client.get(item_url(event, task.id))
    assert_response(fetched, 200)
    assert fetched.json()["status"] == TaskStatus.IN_PROGRESS.value
    assert fetched.json()["title"] == "Test task"


@pytest.mark.parametrize(
    "payload",
    [
        {"title": "Assignee cannot rename"},
        {"description": "Assignee cannot edit"},
        {"priority": "HIGH"},
        {"dueAt": "2026-05-01T09:00:00Z"},
        {"assigneeId": None},
        {"agendaItemId": None},
        {"assigneeId": str(uuid4())},
    ],
)
async def test_assignee_cannot_change_any_other_field(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
    payload: dict[str, Any],
) -> None:
    owner, _, event = await owned_event(client, db_session, clock)
    assignee = await add_event_staff(client, db_session, clock, event, EventRole.STAFF)
    task = await factories.create_task(
        db_session,
        event,
        created_by=owner,
        assignee=assignee,
    )

    response = await client.patch(item_url(event, task.id), json=payload)

    assert_error(response, 403, "task_access_denied")


async def test_assignee_cannot_change_the_status_of_another_task(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    owner, _, event = await owned_event(client, db_session, clock)
    await add_event_staff(client, db_session, clock, event, EventRole.STAFF)
    other = await factories.create_user(
        db_session,
        email=f"other-{uuid4().hex[:8]}@example.com",
    )
    task = await factories.create_task(
        db_session,
        event,
        created_by=owner,
        assignee=other,
    )

    response = await client.patch(
        item_url(event, task.id),
        json={"status": TaskStatus.IN_PROGRESS.value},
    )

    assert_error(response, 403, "task_access_denied")


async def test_unassigned_event_staff_cannot_change_status(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    owner, _, event = await owned_event(client, db_session, clock)
    await add_event_staff(client, db_session, clock, event, EventRole.STAFF)
    task = await factories.create_task(db_session, event, created_by=owner)

    response = await client.patch(
        item_url(event, task.id),
        json={"status": TaskStatus.IN_PROGRESS.value},
    )

    assert_error(response, 403, "task_access_denied")


async def test_manager_can_change_status_and_other_fields_together(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    owner, _, event = await owned_event(client, db_session, clock)
    task = await factories.create_task(db_session, event, created_by=owner)

    response = await client.patch(
        item_url(event, task.id),
        json={
            "status": TaskStatus.IN_PROGRESS.value,
            "title": "Manager edit",
            "priority": "HIGH",
        },
    )

    assert_response(response, 200)
    body = response.json()
    assert body["status"] == TaskStatus.IN_PROGRESS.value
    assert body["title"] == "Manager edit"
    assert body["priority"] == "HIGH"
    assert body["completedAt"] is None


async def test_assignee_loses_status_rights_after_reassignment(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    owner, _, event = await owned_event(client, db_session, clock)
    assignee = await add_event_staff(client, db_session, clock, event, EventRole.STAFF)
    task = await factories.create_task(
        db_session,
        event,
        created_by=owner,
        assignee=assignee,
    )
    other = await factories.create_user(
        db_session,
        email=f"replacement-{uuid4().hex[:8]}@example.com",
    )

    await authenticate(client, db_session, clock, owner)
    reassigned = await client.patch(
        item_url(event, task.id),
        json={"assigneeId": str(other.id)},
    )
    assert_response(reassigned, 200)
    assert reassigned.json()["assigneeId"] == str(other.id)

    await authenticate(client, db_session, clock, assignee)
    denied = await client.patch(
        item_url(event, task.id),
        json={"status": TaskStatus.IN_PROGRESS.value},
    )
    assert_error(denied, 403, "task_access_denied")


# ---------------------------------------------------------------------------
# 3. Status transition matrix and completedAt
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("start", "target", "allowed"),
    [
        (TaskStatus.TODO, TaskStatus.TODO, True),
        (TaskStatus.TODO, TaskStatus.IN_PROGRESS, True),
        (TaskStatus.TODO, TaskStatus.BLOCKED, True),
        (TaskStatus.TODO, TaskStatus.DONE, False),
        (TaskStatus.IN_PROGRESS, TaskStatus.TODO, True),
        (TaskStatus.IN_PROGRESS, TaskStatus.IN_PROGRESS, True),
        (TaskStatus.IN_PROGRESS, TaskStatus.BLOCKED, True),
        (TaskStatus.IN_PROGRESS, TaskStatus.DONE, True),
        (TaskStatus.BLOCKED, TaskStatus.TODO, True),
        (TaskStatus.BLOCKED, TaskStatus.IN_PROGRESS, True),
        (TaskStatus.BLOCKED, TaskStatus.BLOCKED, True),
        (TaskStatus.BLOCKED, TaskStatus.DONE, False),
        (TaskStatus.DONE, TaskStatus.TODO, False),
        (TaskStatus.DONE, TaskStatus.IN_PROGRESS, True),
        (TaskStatus.DONE, TaskStatus.BLOCKED, False),
        (TaskStatus.DONE, TaskStatus.DONE, True),
    ],
)
async def test_transition_matrix(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
    start: TaskStatus,
    target: TaskStatus,
    allowed: bool,
) -> None:
    owner, _, event = await owned_event(client, db_session, clock)
    task = await factories.create_task(
        db_session,
        event,
        created_by=owner,
        status=start,
        completed_at=clock.now() if start == TaskStatus.DONE else None,
    )

    response = await client.patch(
        item_url(event, task.id),
        json={"status": target.value},
    )

    if not allowed:
        assert_error(response, 409, "task_status_transition")
        fetched = await client.get(item_url(event, task.id))
        assert_response(fetched, 200)
        assert fetched.json()["status"] == start.value
        return

    assert_response(response, 200)
    body = response.json()
    assert body["status"] == target.value
    if start == TaskStatus.IN_PROGRESS and target == TaskStatus.DONE:
        assert parse_instant(body["completedAt"]) == clock.now()
    elif start == TaskStatus.DONE and target == TaskStatus.DONE:
        assert parse_instant(body["completedAt"]) == clock.now()
    else:
        assert body["completedAt"] is None


async def test_completed_at_lifecycle_and_client_cannot_set_it(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    owner, _, event = await owned_event(client, db_session, clock)
    task = await factories.create_task(db_session, event, created_by=owner)
    url = item_url(event, task.id)

    started = await client.patch(url, json={"status": TaskStatus.IN_PROGRESS.value})
    assert_response(started, 200)
    assert started.json()["completedAt"] is None

    done = await client.patch(url, json={"status": TaskStatus.DONE.value})
    assert_response(done, 200)
    completed_at = done.json()["completedAt"]
    assert completed_at is not None
    assert parse_instant(completed_at) == clock.now()

    same_status = await client.patch(url, json={"status": TaskStatus.DONE.value})
    assert_response(same_status, 200)
    assert same_status.json()["completedAt"] == completed_at

    clock.advance(minutes=15)
    edited = await client.patch(url, json={"title": "Still done"})
    assert_response(edited, 200)
    assert edited.json()["completedAt"] == completed_at

    reopened = await client.patch(url, json={"status": TaskStatus.IN_PROGRESS.value})
    assert_response(reopened, 200)
    assert reopened.json()["completedAt"] is None

    closed_again = await client.patch(url, json={"status": TaskStatus.DONE.value})
    assert_response(closed_again, 200)
    assert parse_instant(closed_again.json()["completedAt"]) == clock.now()

    # Unknown fields are not accepted into the update schema. Whether the API
    # ignores them or rejects them, the server-owned timestamp must not move.
    for attempt in (
        {"completedAt": "2030-01-01T00:00:00Z"},
        {"completedAt": None},
    ):
        response = await client.patch(url, json=attempt)
        assert response.status_code in (200, 422), response.text
        if response.status_code == 200:
            assert parse_instant(response.json()["completedAt"]) == clock.now()


# ---------------------------------------------------------------------------
# 4. Assignment validation and explicit nulls
# ---------------------------------------------------------------------------


async def test_unknown_assignee_returns_404_on_create_and_patch(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    owner, _, event = await owned_event(client, db_session, clock)
    task = await factories.create_task(db_session, event, created_by=owner)
    missing = uuid4()

    created = await client.post(
        collection_url(event),
        json=task_payload(assigneeId=str(missing)),
    )
    assert_error(created, 404, "assignee_not_found")

    patched = await client.patch(
        item_url(event, task.id),
        json={"assigneeId": str(missing)},
    )
    assert_error(patched, 404, "assignee_not_found")

    fetched = await client.get(item_url(event, task.id))
    assert_response(fetched, 200)
    assert fetched.json()["assigneeId"] is None


@pytest.mark.parametrize("status", [UserStatus.PENDING, UserStatus.BLOCKED])
async def test_inactive_assignee_returns_422_on_create_and_patch(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
    status: UserStatus,
) -> None:
    owner, _, event = await owned_event(client, db_session, clock)
    task = await factories.create_task(db_session, event, created_by=owner)
    inactive = await factories.create_user(
        db_session,
        email=f"inactive-{uuid4().hex[:8]}@example.com",
        status=status,
    )

    created = await client.post(
        collection_url(event),
        json=task_payload(assigneeId=str(inactive.id)),
    )
    assert_error(created, 422, "assignee_unavailable")

    patched = await client.patch(
        item_url(event, task.id),
        json={"assigneeId": str(inactive.id)},
    )
    assert_error(patched, 422, "assignee_unavailable")


async def test_assign_then_clear_with_null(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    owner, _, event = await owned_event(client, db_session, clock)
    task = await factories.create_task(db_session, event, created_by=owner)
    assignee = await factories.create_user(
        db_session,
        email=f"assignee-{uuid4().hex[:8]}@example.com",
    )

    assigned = await client.patch(
        item_url(event, task.id),
        json={"assigneeId": str(assignee.id)},
    )
    assert_response(assigned, 200)
    assert assigned.json()["assigneeId"] == str(assignee.id)

    cleared = await client.patch(
        item_url(event, task.id),
        json={"assigneeId": None},
    )
    assert_response(cleared, 200)
    assert cleared.json()["assigneeId"] is None


@pytest.mark.parametrize("field", ["title", "status", "priority"])
async def test_explicit_null_for_required_fields_returns_422(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
    field: str,
) -> None:
    owner, _, event = await owned_event(client, db_session, clock)
    task = await factories.create_task(db_session, event, created_by=owner)

    response = await client.patch(item_url(event, task.id), json={field: None})

    assert_error(response, 422, "validation_error")

    fetched = await client.get(item_url(event, task.id))
    assert_response(fetched, 200)
    assert fetched.json()["status"] == TaskStatus.TODO.value
    assert fetched.json()["title"] == "Test task"
    assert fetched.json()["priority"] == "NORMAL"


async def test_null_clears_optional_fields(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    owner, _, event = await owned_event(client, db_session, clock)
    agenda_item = await factories.create_agenda_item(db_session, event)
    task = await factories.create_task(
        db_session,
        event,
        created_by=owner,
        description="Temporary",
        due_at=DUE,
        agenda_item=agenda_item,
    )

    cleared = await client.patch(
        item_url(event, task.id),
        json={"description": None, "dueAt": None, "agendaItemId": None},
    )

    assert_response(cleared, 200)
    body = cleared.json()
    assert body["description"] is None
    assert body["dueAt"] is None
    assert body["agendaItemId"] is None
    assert body["title"] == "Test task"
    assert body["status"] == TaskStatus.TODO.value
    assert body["priority"] == "NORMAL"


# ---------------------------------------------------------------------------
# 5. Agenda item scoping
# ---------------------------------------------------------------------------


async def test_agenda_item_from_the_same_event_attaches_and_can_be_replaced(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    _, _, event = await owned_event(client, db_session, clock)
    first = await factories.create_agenda_item(db_session, event)
    second = await factories.create_agenda_item(db_session, event)

    created = await client.post(
        collection_url(event),
        json=task_payload(agendaItemId=str(first.id)),
    )
    assert_response(created, 201)
    assert created.json()["agendaItemId"] == str(first.id)
    task_id = created.json()["id"]

    replaced = await client.patch(
        item_url(event, task_id),
        json={"agendaItemId": str(second.id)},
    )
    assert_response(replaced, 200)
    assert replaced.json()["agendaItemId"] == str(second.id)


async def test_agenda_item_from_another_event_is_rejected(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    owner, organizer, event = await owned_event(client, db_session, clock)
    other_event = await factories.create_event(
        db_session,
        organizer=organizer,
        created_by=owner,
    )
    other_item = await factories.create_agenda_item(db_session, other_event)
    task = await factories.create_task(db_session, event, created_by=owner)

    created = await client.post(
        collection_url(event),
        json=task_payload(agendaItemId=str(other_item.id)),
    )
    assert_error(created, 404, "agenda_item_not_found")

    patched = await client.patch(
        item_url(event, task.id),
        json={"agendaItemId": str(other_item.id)},
    )
    assert_error(patched, 404, "agenda_item_not_found")

    unknown = await client.patch(
        item_url(event, task.id),
        json={"agendaItemId": str(uuid4())},
    )
    assert_error(unknown, 404, "agenda_item_not_found")

    fetched = await client.get(item_url(event, task.id))
    assert_response(fetched, 200)
    assert fetched.json()["agendaItemId"] is None


async def test_deleting_an_agenda_item_nulls_the_task_link(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    owner, _, event = await owned_event(client, db_session, clock)
    agenda_item = await factories.create_agenda_item(db_session, event)
    task = await factories.create_task(
        db_session,
        event,
        created_by=owner,
        agenda_item=agenda_item,
    )
    task_id = task.id
    owner_id = owner.id

    deleted = await client.delete(
        f"/api/v1/events/{event.id}/agenda-items/{agenda_item.id}",
    )
    assert_response(deleted, 204)

    db_session.expire_all()
    refreshed = await db_session.get(Task, task_id)
    assert refreshed is not None
    assert refreshed.agenda_item_id is None
    assert refreshed.created_by_id == owner_id


# ---------------------------------------------------------------------------
# 6. Filters, pagination and ordering
# ---------------------------------------------------------------------------


async def test_assignee_filter_is_scoped_to_the_event(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    owner, organizer, event = await owned_event(client, db_session, clock)
    other_event = await factories.create_event(
        db_session,
        organizer=organizer,
        created_by=owner,
    )
    first = await factories.create_user(
        db_session,
        email=f"first-{uuid4().hex[:8]}@example.com",
    )
    second = await factories.create_user(
        db_session,
        email=f"second-{uuid4().hex[:8]}@example.com",
    )
    first_a = await factories.create_task(db_session, event, created_by=owner, assignee=first)
    first_b = await factories.create_task(db_session, event, created_by=owner, assignee=first)
    second_task = await factories.create_task(
        db_session,
        event,
        created_by=owner,
        assignee=second,
    )
    await factories.create_task(db_session, event, created_by=owner)
    foreign = await factories.create_task(
        db_session,
        other_event,
        created_by=owner,
        assignee=first,
    )

    filtered = await client.get(
        collection_url(event),
        params={"assigneeId": str(first.id)},
    )
    assert_response(filtered, 200)
    body = filtered.json()
    assert body["total"] == 2
    assert {item["id"] for item in body["items"]} == {
        str(first_a.id),
        str(first_b.id),
    }
    assert str(foreign.id) not in {item["id"] for item in body["items"]}

    only_second = await client.get(
        collection_url(event),
        params={"assigneeId": str(second.id)},
    )
    assert_response(only_second, 200)
    assert only_second.json()["total"] == 1
    assert [item["id"] for item in only_second.json()["items"]] == [str(second_task.id)]

    unknown = await client.get(
        collection_url(event),
        params={"assigneeId": str(uuid4())},
    )
    assert_response(unknown, 200)
    assert unknown.json()["total"] == 0
    assert unknown.json()["items"] == []

    all_tasks = await client.get(collection_url(event))
    assert_response(all_tasks, 200)
    assert all_tasks.json()["total"] == 4

    foreign_tasks = await client.get(
        collection_url(other_event),
        params={"assigneeId": str(first.id)},
    )
    assert_response(foreign_tasks, 200)
    assert foreign_tasks.json()["total"] == 1
    assert [item["id"] for item in foreign_tasks.json()["items"]] == [str(foreign.id)]


async def test_offset_beyond_total_returns_an_empty_page(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    owner, _, event = await owned_event(client, db_session, clock)
    await factories.create_task(db_session, event, created_by=owner)
    await factories.create_task(db_session, event, created_by=owner)

    beyond = await client.get(
        collection_url(event),
        params={"limit": 1, "offset": 5},
    )
    assert_response(beyond, 200)
    body = beyond.json()
    assert body["total"] == 2
    assert body["limit"] == 1
    assert body["offset"] == 5
    assert body["items"] == []


@pytest.mark.parametrize(
    "params",
    [
        {"limit": 0},
        {"limit": 101},
        {"limit": -1},
        {"offset": -1},
        {"offset": -10},
    ],
)
async def test_pagination_bounds_are_enforced(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
    params: dict[str, int],
) -> None:
    _, _, event = await owned_event(client, db_session, clock)

    response = await client.get(collection_url(event), params=params)

    assert_error(response, 422, "validation_error")


async def test_limit_100_is_the_inclusive_upper_bound(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    owner, _, event = await owned_event(client, db_session, clock)
    start = datetime(2026, 1, 1, 0, tzinfo=UTC)
    for index in range(101):
        await factories.create_task(
            db_session,
            event,
            created_by=owner,
            title=f"Task {index}",
            created_at=start + timedelta(minutes=index),
        )

    first_page = await client.get(
        collection_url(event),
        params={"limit": 100},
    )
    assert_response(first_page, 200)
    body = first_page.json()
    assert body["total"] == 101
    assert body["limit"] == 100
    assert len(body["items"]) == 100
    assert body["items"][0]["title"] == "Task 0"

    second_page = await client.get(
        collection_url(event),
        params={"limit": 100, "offset": 100},
    )
    assert_response(second_page, 200)
    assert second_page.json()["total"] == 101
    assert [item["title"] for item in second_page.json()["items"]] == ["Task 100"]


async def test_order_is_due_nulls_last_then_created_then_id(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    owner, _, event = await owned_event(client, db_session, clock)
    no_due = await factories.create_task(
        db_session,
        event,
        created_by=owner,
        title="No due",
        created_at=datetime(2026, 1, 1, 10, tzinfo=UTC),
    )
    later = await factories.create_task(
        db_session,
        event,
        created_by=owner,
        title="Later due",
        due_at=datetime(2026, 5, 2, 9, tzinfo=UTC),
    )
    earlier_late_created = await factories.create_task(
        db_session,
        event,
        created_by=owner,
        title="Earlier due, later created",
        due_at=datetime(2026, 5, 1, 9, tzinfo=UTC),
        created_at=datetime(2026, 1, 2, tzinfo=UTC),
    )
    earlier_early_created = await factories.create_task(
        db_session,
        event,
        created_by=owner,
        title="Earlier due, earlier created",
        due_at=datetime(2026, 5, 1, 9, tzinfo=UTC),
        created_at=datetime(2026, 1, 1, tzinfo=UTC),
    )
    tie_a = await factories.create_task(
        db_session,
        event,
        created_by=owner,
        title="Tie A",
        due_at=datetime(2026, 6, 1, 9, tzinfo=UTC),
        created_at=datetime(2026, 2, 1, tzinfo=UTC),
    )
    tie_b = await factories.create_task(
        db_session,
        event,
        created_by=owner,
        title="Tie B",
        due_at=datetime(2026, 6, 1, 9, tzinfo=UTC),
        created_at=datetime(2026, 2, 1, tzinfo=UTC),
    )
    ties = sorted([tie_a, tie_b], key=lambda task: str(task.id))
    expected = [
        earlier_early_created,
        earlier_late_created,
        later,
        *ties,
        no_due,
    ]

    response = await client.get(collection_url(event))

    assert_response(response, 200)
    assert [item["id"] for item in response.json()["items"]] == [str(task.id) for task in expected]


# ---------------------------------------------------------------------------
# 7. Cross-event isolation
# ---------------------------------------------------------------------------


async def test_task_is_not_reachable_through_another_event(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    owner, organizer, event = await owned_event(client, db_session, clock)
    other_event = await factories.create_event(
        db_session,
        organizer=organizer,
        created_by=owner,
    )
    task = await factories.create_task(db_session, event, created_by=owner)
    other_task = await factories.create_task(db_session, other_event, created_by=owner)

    fetched = await client.get(item_url(other_event, task.id))
    assert_error(fetched, 404, "task_not_found")

    patched = await client.patch(
        item_url(other_event, task.id),
        json={"status": TaskStatus.IN_PROGRESS.value},
    )
    assert_error(patched, 404, "task_not_found")

    listed_other = await client.get(collection_url(other_event))
    assert_response(listed_other, 200)
    assert [item["id"] for item in listed_other.json()["items"]] == [str(other_task.id)]

    listed_event = await client.get(collection_url(event))
    assert_response(listed_event, 200)
    assert [item["id"] for item in listed_event.json()["items"]] == [str(task.id)]


async def test_unknown_task_in_an_existing_event_is_not_found(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    _, _, event = await owned_event(client, db_session, clock)
    missing = uuid4()

    fetched = await client.get(item_url(event, missing))
    assert_error(fetched, 404, "task_not_found")

    updated = await client.patch(
        item_url(event, missing),
        json={"status": TaskStatus.IN_PROGRESS.value},
    )
    assert_error(updated, 404, "task_not_found")


# ---------------------------------------------------------------------------
# 8. Cancelled event
# ---------------------------------------------------------------------------


async def test_cancelled_event_blocks_writes_but_allows_reads(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    owner, _, event = await owned_event(
        client,
        db_session,
        clock,
        status=EventStatus.CANCELLED,
    )
    task = await factories.create_task(db_session, event, created_by=owner)

    listed = await client.get(collection_url(event))
    assert_response(listed, 200)
    assert listed.json()["total"] == 1

    fetched = await client.get(item_url(event, task.id))
    assert_response(fetched, 200)

    created = await client.post(collection_url(event), json=task_payload())
    assert_error(created, 409, "event_cancelled")

    updated = await client.patch(
        item_url(event, task.id),
        json={"title": "Cancelled events freeze tasks"},
    )
    assert_error(updated, 409, "event_cancelled")

    moved = await client.patch(
        item_url(event, task.id),
        json={"status": TaskStatus.IN_PROGRESS.value},
    )
    assert_error(moved, 409, "event_cancelled")


# ---------------------------------------------------------------------------
# 9. Cascades and database state
# ---------------------------------------------------------------------------


async def test_deleting_the_event_cascades_to_tasks(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    owner, _, event = await owned_event(
        client,
        db_session,
        clock,
        status=EventStatus.DRAFT,
    )
    first = await factories.create_task(db_session, event, created_by=owner)
    second = await factories.create_task(db_session, event, created_by=owner)
    first_id = first.id
    second_id = second.id
    event_id = event.id

    deleted = await client.delete(f"/api/v1/events/{event_id}")
    assert_response(deleted, 204)

    db_session.expire_all()
    assert await db_session.get(Task, first_id) is None
    assert await db_session.get(Task, second_id) is None
    remaining = (await db_session.scalars(select(Task).where(Task.event_id == event_id))).all()
    assert remaining == []


async def test_deleting_the_assignee_clears_the_assignment(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    owner, _, event = await owned_event(client, db_session, clock)
    assignee = await factories.create_user(
        db_session,
        email=f"assignee-{uuid4().hex[:8]}@example.com",
    )
    task = await factories.create_task(
        db_session,
        event,
        created_by=owner,
        assignee=assignee,
    )
    task_id = task.id
    owner_id = owner.id

    await db_session.delete(assignee)
    await db_session.flush()
    db_session.expire_all()

    refreshed = await db_session.get(Task, task_id)
    assert refreshed is not None
    assert refreshed.assignee_id is None
    assert refreshed.created_by_id == owner_id


# ---------------------------------------------------------------------------
# 10. Wire shape
# ---------------------------------------------------------------------------


async def test_location_header_camel_case_and_list_get_parity(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    owner, _, event = await owned_event(client, db_session, clock)
    assignee = await factories.create_user(
        db_session,
        email=f"assignee-{uuid4().hex[:8]}@example.com",
    )
    agenda_item = await factories.create_agenda_item(db_session, event)

    created = await client.post(
        collection_url(event),
        json=task_payload(
            assigneeId=str(assignee.id),
            agendaItemId=str(agenda_item.id),
            dueAt="2026-05-01T09:00:00Z",
        ),
    )
    assert_response(created, 201)
    body = created.json()

    assert created.headers["location"] == (f"/api/v1/events/{event.id}/tasks/{body['id']}")
    assert set(body) == TASK_FIELDS
    assert all("_" not in key for key in body)
    for key in (
        "eventId",
        "assigneeId",
        "createdById",
        "agendaItemId",
        "dueAt",
        "createdAt",
        "completedAt",
    ):
        assert key in body
    assert body["eventId"] == str(event.id)
    assert body["assigneeId"] == str(assignee.id)
    assert body["createdById"] == str(owner.id)
    assert body["agendaItemId"] == str(agenda_item.id)
    assert parse_instant(body["dueAt"]) == DUE
    assert parse_instant(body["createdAt"]).tzinfo is not None
    assert body["completedAt"] is None

    fetched = await client.get(item_url(event, body["id"]))
    assert_response(fetched, 200)
    assert fetched.json() == body

    listed = await client.get(collection_url(event))
    assert_response(listed, 200)
    assert listed.json()["items"] == [body]

    patched = await client.patch(
        item_url(event, body["id"]),
        json={"title": "Wire shape updated", "priority": "HIGH"},
    )
    assert_response(patched, 200)
    patched_body = patched.json()
    assert patched_body["createdAt"] == body["createdAt"]
    assert set(patched_body) == TASK_FIELDS

    fetched_after = await client.get(item_url(event, body["id"]))
    assert_response(fetched_after, 200)
    assert fetched_after.json() == patched_body

    listed_after = await client.get(collection_url(event))
    assert_response(listed_after, 200)
    assert listed_after.json()["items"] == [patched_body]


# ---------------------------------------------------------------------------
# 11. Due date awareness
# ---------------------------------------------------------------------------


async def test_naive_due_at_is_rejected(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    owner, _, event = await owned_event(client, db_session, clock)
    task = await factories.create_task(db_session, event, created_by=owner)

    created = await client.post(
        collection_url(event),
        json=task_payload(dueAt="2026-05-01T09:00:00"),
    )
    assert_error(created, 422, "validation_error")

    patched = await client.patch(
        item_url(event, task.id),
        json={"dueAt": "2026-05-01T09:00:00"},
    )
    assert_error(patched, 422, "validation_error")

    fetched = await client.get(item_url(event, task.id))
    assert_response(fetched, 200)
    assert fetched.json()["dueAt"] is None


async def test_equivalent_offsets_are_stored_as_the_same_aware_instant(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    _, _, event = await owned_event(client, db_session, clock)
    created = await client.post(
        collection_url(event),
        json=task_payload(dueAt="2026-05-01T09:00:00Z"),
    )
    assert_response(created, 201)
    body = created.json()
    task_id = body["id"]
    assert assert_aware(body["dueAt"]) == DUE

    for offset in (
        "2026-05-01T11:00:00+02:00",
        "2026-05-01T04:00:00-05:00",
    ):
        patched = await client.patch(
            item_url(event, task_id),
            json={"dueAt": offset},
        )
        assert_response(patched, 200)
        assert assert_aware(patched.json()["dueAt"]) == DUE

    db_session.expire_all()
    stored = await db_session.get(Task, UUID(task_id))
    assert stored is not None
    assert stored.due_at is not None
    assert stored.due_at.tzinfo is not None
    assert stored.due_at == DUE


# ---------------------------------------------------------------------------
# Extra edge cases: empty input and unknown event
# ---------------------------------------------------------------------------


async def test_create_with_empty_payload_is_rejected(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    _, _, event = await owned_event(client, db_session, clock)

    response = await client.post(collection_url(event), json={})

    assert_error(response, 422, "validation_error")


async def test_unknown_event_is_not_found(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    await owned_event(client, db_session, clock)
    missing = uuid4()

    created = await client.post(
        f"/api/v1/events/{missing}/tasks",
        json=task_payload(),
    )
    assert_error(created, 404, "event_not_found")

    listed = await client.get(f"/api/v1/events/{missing}/tasks")
    assert_error(listed, 404, "event_not_found")
