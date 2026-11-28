"""CRUD, assignments and status transitions of staff tasks (issue #104)."""

from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.events.enums import EventStatus
from app.events.models import Event
from app.organizers.enums import EventRole, OrganizerRole
from app.organizers.models import Organizer
from app.tasks.enums import TaskStatus
from app.users.models import User, UserStatus
from tests import factories
from tests.helpers import authenticate, login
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


def task_payload(**overrides: Any) -> dict[str, Any]:
    values: dict[str, Any] = {
        "title": "Set up the booth",
        "description": "Hall A, next to the entrance",
        "priority": "NORMAL",
    }
    values.update(overrides)
    return values


def parse_instant(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


async def owner_event(
    db_session: AsyncSession,
    **overrides: Any,
) -> tuple[User, Organizer, Event]:
    """An event whose organizer team has one owner; nobody is signed in."""
    owner = await factories.create_user(
        db_session,
        email=f"owner-{uuid4().hex[:8]}@example.com",
    )
    organizer = await factories.create_organizer(db_session)
    await factories.create_membership(
        db_session,
        organizer,
        owner,
        role=OrganizerRole.OWNER,
    )
    event = await factories.create_event(
        db_session,
        organizer=organizer,
        created_by=owner,
        **overrides,
    )
    return owner, organizer, event


async def managed_event(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
    **overrides: Any,
) -> tuple[User, Organizer, Event]:
    """An event owned by the signed-in user."""
    owner = await login(client, db_session, clock)
    organizer = await factories.create_organizer(db_session)
    await factories.create_membership(
        db_session,
        organizer,
        owner,
        role=OrganizerRole.OWNER,
    )
    event = await factories.create_event(
        db_session,
        organizer=organizer,
        created_by=owner,
        **overrides,
    )
    return owner, organizer, event


async def staff_event(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
    role: EventRole,
) -> tuple[User, Event, User]:
    """An event with a signed-in event staff member and a pre-created task."""
    owner, _, event = await owner_event(db_session)
    task = await factories.create_task(db_session, event, created_by=owner)
    staff = await login(client, db_session, clock)
    await factories.create_event_staff(db_session, event, staff, role=role)
    return owner, event, task


async def test_event_lead_creates_assigns_and_reads(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    _, _, event = await owner_event(db_session)
    lead = await login(client, db_session, clock)
    await factories.create_event_staff(db_session, event, lead, role=EventRole.LEAD)
    assignee = await factories.create_user(
        db_session,
        email=f"assignee-{uuid4().hex[:8]}@example.com",
    )

    created = await client.post(
        f"/api/v1/events/{event.id}/tasks",
        json=task_payload(assigneeId=str(assignee.id)),
    )

    assert_response(created, 201)
    body = created.json()
    assert set(body) == TASK_FIELDS
    assert body["eventId"] == str(event.id)
    assert body["title"] == "Set up the booth"
    assert body["description"] == "Hall A, next to the entrance"
    assert body["status"] == "TODO"
    assert body["priority"] == "NORMAL"
    assert body["dueAt"] is None
    assert body["assigneeId"] == str(assignee.id)
    assert body["createdById"] == str(lead.id)
    assert body["agendaItemId"] is None
    assert body["completedAt"] is None
    assert created.headers["location"] == (f"/api/v1/events/{event.id}/tasks/{body['id']}")

    listed = await client.get(f"/api/v1/events/{event.id}/tasks")
    assert_response(listed, 200)
    assert listed.json()["total"] == 1
    assert [item["id"] for item in listed.json()["items"]] == [body["id"]]

    fetched = await client.get(f"/api/v1/events/{event.id}/tasks/{body['id']}")
    assert_response(fetched, 200)
    assert fetched.json()["createdById"] == str(lead.id)

    renamed = await client.patch(
        f"/api/v1/events/{event.id}/tasks/{body['id']}",
        json={"title": "Booth is ready"},
    )
    assert_response(renamed, 200)
    assert renamed.json()["title"] == "Booth is ready"


@pytest.mark.parametrize("role", [EventRole.STAFF, EventRole.VOLUNTEER])
async def test_event_staff_and_volunteer_read_but_cannot_modify(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
    role: EventRole,
) -> None:
    _, event, task = await staff_event(client, db_session, clock, role)

    listed = await client.get(f"/api/v1/events/{event.id}/tasks")
    assert_response(listed, 200)
    assert [item["id"] for item in listed.json()["items"]] == [str(task.id)]

    fetched = await client.get(f"/api/v1/events/{event.id}/tasks/{task.id}")
    assert_response(fetched, 200)

    created = await client.post(
        f"/api/v1/events/{event.id}/tasks",
        json=task_payload(),
    )
    assert_response(created, 403)
    assert created.json()["error"]["code"] == "task_access_denied"

    updated = await client.patch(
        f"/api/v1/events/{event.id}/tasks/{task.id}",
        json={"title": "Staff cannot rename"},
    )
    assert_response(updated, 403)
    assert updated.json()["error"]["code"] == "task_access_denied"

    assigned = await client.patch(
        f"/api/v1/events/{event.id}/tasks/{task.id}",
        json={"assigneeId": str(uuid4())},
    )
    assert_response(assigned, 403)
    assert assigned.json()["error"]["code"] == "task_access_denied"


async def test_owner_admin_and_manager_manage_tasks(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    owner, organizer, event = await owner_event(db_session)
    admin = await factories.create_user(
        db_session,
        email=f"admin-{uuid4().hex[:8]}@example.com",
    )
    manager = await factories.create_user(
        db_session,
        email=f"manager-{uuid4().hex[:8]}@example.com",
    )
    await factories.create_membership(db_session, organizer, admin, role=OrganizerRole.ADMIN)
    await factories.create_membership(
        db_session,
        organizer,
        manager,
        role=OrganizerRole.MANAGER,
    )

    for user in (owner, admin, manager):
        await authenticate(client, db_session, clock, user)
        created = await client.post(
            f"/api/v1/events/{event.id}/tasks",
            json=task_payload(title=f"Task by {user.email}"),
        )
        assert_response(created, 201)
        task_id = created.json()["id"]

        updated = await client.patch(
            f"/api/v1/events/{event.id}/tasks/{task_id}",
            json={"priority": "HIGH"},
        )
        assert_response(updated, 200)
        assert updated.json()["priority"] == "HIGH"


async def test_organizer_member_reads_but_cannot_manage(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    owner, organizer, event = await owner_event(db_session)
    task = await factories.create_task(db_session, event, created_by=owner)
    member = await login(client, db_session, clock)
    await factories.create_membership(
        db_session,
        organizer,
        member,
        role=OrganizerRole.MEMBER,
    )

    listed = await client.get(f"/api/v1/events/{event.id}/tasks")
    assert_response(listed, 200)
    assert listed.json()["total"] == 1

    fetched = await client.get(f"/api/v1/events/{event.id}/tasks/{task.id}")
    assert_response(fetched, 200)

    created = await client.post(
        f"/api/v1/events/{event.id}/tasks",
        json=task_payload(),
    )
    assert_response(created, 403)
    assert created.json()["error"]["code"] == "task_access_denied"

    updated = await client.patch(
        f"/api/v1/events/{event.id}/tasks/{task.id}",
        json={"title": "Members cannot rename"},
    )
    assert_response(updated, 403)
    assert updated.json()["error"]["code"] == "task_access_denied"


async def test_speaker_only_cannot_read_tasks(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    _, event, task = await staff_event(client, db_session, clock, EventRole.SPEAKER)

    listed = await client.get(f"/api/v1/events/{event.id}/tasks")
    assert_response(listed, 403)
    assert listed.json()["error"]["code"] == "task_access_denied"

    fetched = await client.get(f"/api/v1/events/{event.id}/tasks/{task.id}")
    assert_response(fetched, 403)
    assert fetched.json()["error"]["code"] == "task_access_denied"


async def test_foreign_team_is_forbidden(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    owner, _, event = await owner_event(db_session)
    await factories.create_task(db_session, event, created_by=owner)
    stranger = await login(client, db_session, clock)
    foreign = await factories.create_organizer(db_session)
    await factories.create_membership(db_session, foreign, stranger, role=OrganizerRole.MEMBER)

    response = await client.get(f"/api/v1/events/{event.id}/tasks")

    assert_response(response, 403)
    assert response.json()["error"]["code"] == "task_access_denied"


async def test_unauthenticated_requests_return_401(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    owner, _, event = await owner_event(db_session)
    task = await factories.create_task(db_session, event, created_by=owner)
    client.cookies.clear()

    listed = await client.get(f"/api/v1/events/{event.id}/tasks")
    assert_response(listed, 401)

    created = await client.post(
        f"/api/v1/events/{event.id}/tasks",
        json=task_payload(),
    )
    assert_response(created, 401)

    updated = await client.patch(
        f"/api/v1/events/{event.id}/tasks/{task.id}",
        json={"status": "IN_PROGRESS"},
    )
    assert_response(updated, 401)


async def test_inactive_user_is_rejected(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    owner, _, event = await owner_event(db_session)
    await factories.create_task(db_session, event, created_by=owner)
    await login(client, db_session, clock, status=UserStatus.PENDING)

    listed = await client.get(f"/api/v1/events/{event.id}/tasks")
    assert_response(listed, 403)
    assert listed.json()["error"]["code"] == "inactive_user"

    created = await client.post(
        f"/api/v1/events/{event.id}/tasks",
        json=task_payload(),
    )
    assert_response(created, 403)
    assert created.json()["error"]["code"] == "inactive_user"


async def test_assignee_moves_own_task_between_statuses(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    owner, _, event = await owner_event(db_session)
    assignee = await login(client, db_session, clock)
    await factories.create_event_staff(db_session, event, assignee, role=EventRole.STAFF)
    task = await factories.create_task(
        db_session,
        event,
        created_by=owner,
        assignee=assignee,
    )

    started = await client.patch(
        f"/api/v1/events/{event.id}/tasks/{task.id}",
        json={"status": "IN_PROGRESS"},
    )
    assert_response(started, 200)
    assert started.json()["status"] == "IN_PROGRESS"

    done = await client.patch(
        f"/api/v1/events/{event.id}/tasks/{task.id}",
        json={"status": "DONE"},
    )
    assert_response(done, 200)
    assert done.json()["status"] == "DONE"
    assert done.json()["completedAt"] is not None


@pytest.mark.parametrize(
    "payload",
    [
        {"title": "Assignee cannot rename"},
        {"description": "Assignee cannot edit"},
        {"priority": "HIGH"},
        {"dueAt": "2026-05-01T09:00:00Z"},
        {"assigneeId": None},
        {"agendaItemId": None},
        {"status": "IN_PROGRESS", "title": "Mixed update"},
    ],
)
async def test_assignee_cannot_change_other_fields(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
    payload: dict[str, Any],
) -> None:
    owner, _, event = await owner_event(db_session)
    assignee = await login(client, db_session, clock)
    await factories.create_event_staff(db_session, event, assignee, role=EventRole.STAFF)
    task = await factories.create_task(
        db_session,
        event,
        created_by=owner,
        assignee=assignee,
    )

    response = await client.patch(
        f"/api/v1/events/{event.id}/tasks/{task.id}",
        json=payload,
    )

    assert_response(response, 403)
    assert response.json()["error"]["code"] == "task_access_denied"


async def test_non_assignee_cannot_change_status(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    owner, _, event = await owner_event(db_session)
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
    other = await login(client, db_session, clock)
    await factories.create_event_staff(db_session, event, other, role=EventRole.STAFF)

    response = await client.patch(
        f"/api/v1/events/{event.id}/tasks/{task.id}",
        json={"status": "IN_PROGRESS"},
    )

    assert_response(response, 403)
    assert response.json()["error"]["code"] == "task_access_denied"


async def test_manager_can_change_every_field(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    owner, _, event = await managed_event(client, db_session, clock)
    task = await factories.create_task(db_session, event, created_by=owner)
    agenda_item = await factories.create_agenda_item(db_session, event)
    assignee = await factories.create_user(
        db_session,
        email=f"assignee-{uuid4().hex[:8]}@example.com",
    )

    response = await client.patch(
        f"/api/v1/events/{event.id}/tasks/{task.id}",
        json={
            "title": "Updated title",
            "description": "Updated description",
            "priority": "URGENT",
            "dueAt": "2026-05-01T09:00:00Z",
            "assigneeId": str(assignee.id),
            "agendaItemId": str(agenda_item.id),
        },
    )

    assert_response(response, 200)
    body = response.json()
    assert body["title"] == "Updated title"
    assert body["description"] == "Updated description"
    assert body["priority"] == "URGENT"
    assert parse_instant(body["dueAt"]) == datetime(2026, 5, 1, 9, tzinfo=UTC)
    assert body["assigneeId"] == str(assignee.id)
    assert body["agendaItemId"] == str(agenda_item.id)
    assert body["status"] == "TODO"

    cleared = await client.patch(
        f"/api/v1/events/{event.id}/tasks/{task.id}",
        json={
            "description": None,
            "dueAt": None,
            "assigneeId": None,
            "agendaItemId": None,
        },
    )
    assert_response(cleared, 200)
    body = cleared.json()
    assert body["description"] is None
    assert body["dueAt"] is None
    assert body["assigneeId"] is None
    assert body["agendaItemId"] is None


@pytest.mark.parametrize(
    ("start", "target", "allowed"),
    [
        (TaskStatus.TODO, TaskStatus.IN_PROGRESS, True),
        (TaskStatus.TODO, TaskStatus.BLOCKED, True),
        (TaskStatus.TODO, TaskStatus.DONE, False),
        (TaskStatus.IN_PROGRESS, TaskStatus.TODO, True),
        (TaskStatus.IN_PROGRESS, TaskStatus.BLOCKED, True),
        (TaskStatus.IN_PROGRESS, TaskStatus.DONE, True),
        (TaskStatus.BLOCKED, TaskStatus.TODO, True),
        (TaskStatus.BLOCKED, TaskStatus.IN_PROGRESS, True),
        (TaskStatus.BLOCKED, TaskStatus.DONE, False),
        (TaskStatus.DONE, TaskStatus.IN_PROGRESS, True),
        (TaskStatus.DONE, TaskStatus.TODO, False),
        (TaskStatus.DONE, TaskStatus.BLOCKED, False),
        (TaskStatus.TODO, TaskStatus.TODO, True),
        (TaskStatus.IN_PROGRESS, TaskStatus.IN_PROGRESS, True),
        (TaskStatus.BLOCKED, TaskStatus.BLOCKED, True),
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
    owner, _, event = await managed_event(client, db_session, clock)
    task = await factories.create_task(
        db_session,
        event,
        created_by=owner,
        status=start,
    )

    response = await client.patch(
        f"/api/v1/events/{event.id}/tasks/{task.id}",
        json={"status": target.value},
    )

    if allowed:
        assert_response(response, 200)
        assert response.json()["status"] == target.value
        return
    assert_response(response, 409)
    assert response.json()["error"]["code"] == "task_status_transition"


async def test_completed_at_follows_the_lifecycle(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    owner, _, event = await managed_event(client, db_session, clock)
    task = await factories.create_task(db_session, event, created_by=owner)
    url = f"/api/v1/events/{event.id}/tasks/{task.id}"

    started = await client.patch(url, json={"status": "IN_PROGRESS"})
    assert_response(started, 200)
    assert started.json()["completedAt"] is None

    done = await client.patch(url, json={"status": "DONE"})
    assert_response(done, 200)
    completed_at = done.json()["completedAt"]
    assert completed_at is not None
    assert parse_instant(completed_at) == clock.now()

    same_status = await client.patch(url, json={"status": "DONE"})
    assert_response(same_status, 200)
    assert same_status.json()["completedAt"] == completed_at

    clock.advance(minutes=10)
    edited = await client.patch(url, json={"title": "Still done"})
    assert_response(edited, 200)
    assert edited.json()["completedAt"] == completed_at

    reopened = await client.patch(url, json={"status": "IN_PROGRESS"})
    assert_response(reopened, 200)
    assert reopened.json()["completedAt"] is None

    closed_again = await client.patch(url, json={"status": "DONE"})
    assert_response(closed_again, 200)
    assert parse_instant(closed_again.json()["completedAt"]) == clock.now()


async def test_list_filters_by_assignee(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    owner, _, event = await managed_event(client, db_session, clock)
    first = await factories.create_user(
        db_session,
        email=f"first-{uuid4().hex[:8]}@example.com",
    )
    second = await factories.create_user(
        db_session,
        email=f"second-{uuid4().hex[:8]}@example.com",
    )
    assigned_first = await factories.create_task(
        db_session,
        event,
        created_by=owner,
        assignee=first,
    )
    await factories.create_task(db_session, event, created_by=owner, assignee=second)
    await factories.create_task(db_session, event, created_by=owner)

    filtered = await client.get(
        f"/api/v1/events/{event.id}/tasks",
        params={"assigneeId": str(first.id)},
    )

    assert_response(filtered, 200)
    body = filtered.json()
    assert body["total"] == 1
    assert [item["id"] for item in body["items"]] == [str(assigned_first.id)]

    unknown = await client.get(
        f"/api/v1/events/{event.id}/tasks",
        params={"assigneeId": str(uuid4())},
    )
    assert_response(unknown, 200)
    assert unknown.json()["total"] == 0
    assert unknown.json()["items"] == []


async def test_list_pagination_and_bounds(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    owner, _, event = await managed_event(client, db_session, clock)
    for index in range(3):
        await factories.create_task(
            db_session,
            event,
            created_by=owner,
            title=f"Task {index}",
            created_at=datetime(2026, 1, 1, 12, index, tzinfo=UTC),
        )

    page = await client.get(
        f"/api/v1/events/{event.id}/tasks",
        params={"limit": 1, "offset": 1},
    )
    assert_response(page, 200)
    body = page.json()
    assert body["total"] == 3
    assert body["limit"] == 1
    assert body["offset"] == 1
    assert len(body["items"]) == 1

    for params in ({"limit": 0}, {"limit": 101}, {"offset": -1}):
        invalid = await client.get(f"/api/v1/events/{event.id}/tasks", params=params)
        assert_response(invalid, 422)


async def test_list_orders_by_due_then_created_then_id(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    owner, _, event = await managed_event(client, db_session, clock)
    no_due = await factories.create_task(
        db_session,
        event,
        created_by=owner,
        title="No due date",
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

    response = await client.get(f"/api/v1/events/{event.id}/tasks")

    assert_response(response, 200)
    assert [item["id"] for item in response.json()["items"]] == [str(task.id) for task in expected]


async def test_task_of_another_event_is_not_found(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    owner, organizer, event = await managed_event(client, db_session, clock)
    other = await factories.create_event(
        db_session,
        organizer=organizer,
        created_by=owner,
    )
    foreign_task = await factories.create_task(db_session, other, created_by=owner)

    fetched = await client.get(f"/api/v1/events/{event.id}/tasks/{foreign_task.id}")
    assert_response(fetched, 404)
    assert fetched.json()["error"]["code"] == "task_not_found"

    updated = await client.patch(
        f"/api/v1/events/{event.id}/tasks/{foreign_task.id}",
        json={"status": "IN_PROGRESS"},
    )
    assert_response(updated, 404)
    assert updated.json()["error"]["code"] == "task_not_found"

    listed = await client.get(f"/api/v1/events/{event.id}/tasks")
    assert_response(listed, 200)
    assert listed.json()["total"] == 0

    other_listed = await client.get(f"/api/v1/events/{other.id}/tasks")
    assert_response(other_listed, 200)
    assert [item["id"] for item in other_listed.json()["items"]] == [str(foreign_task.id)]


async def test_cancelled_event_blocks_writes_but_allows_reads(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    owner, _, event = await managed_event(
        client,
        db_session,
        clock,
        status=EventStatus.CANCELLED,
    )
    task = await factories.create_task(db_session, event, created_by=owner)

    listed = await client.get(f"/api/v1/events/{event.id}/tasks")
    assert_response(listed, 200)
    assert listed.json()["total"] == 1

    fetched = await client.get(f"/api/v1/events/{event.id}/tasks/{task.id}")
    assert_response(fetched, 200)

    created = await client.post(
        f"/api/v1/events/{event.id}/tasks",
        json=task_payload(),
    )
    assert_response(created, 409)
    assert created.json()["error"]["code"] == "event_cancelled"

    updated = await client.patch(
        f"/api/v1/events/{event.id}/tasks/{task.id}",
        json={"title": "Cancelled events freeze tasks"},
    )
    assert_response(updated, 409)
    assert updated.json()["error"]["code"] == "event_cancelled"

    missing = await client.patch(
        f"/api/v1/events/{event.id}/tasks/{uuid4()}",
        json={"title": "Cancelled events hide task existence"},
    )
    assert_response(missing, 404)
    assert missing.json()["error"]["code"] == "task_not_found"


async def test_empty_patch_is_a_noop_for_the_assignee(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    owner, _, event = await owner_event(db_session)
    assignee = await login(client, db_session, clock)
    await factories.create_event_staff(db_session, event, assignee, role=EventRole.STAFF)
    agenda_item = await factories.create_agenda_item(db_session, event)
    task = await factories.create_task(
        db_session,
        event,
        created_by=owner,
        assignee=assignee,
        agenda_item=agenda_item,
        title="Unchanged task",
        description="Unchanged description",
        status=TaskStatus.DONE,
        due_at=datetime(2026, 5, 1, 9, tzinfo=UTC),
        completed_at=clock.now(),
    )
    url = f"/api/v1/events/{event.id}/tasks/{task.id}"
    before = await client.get(url)
    assert_response(before, 200)

    response = await client.patch(url, json={})

    assert_response(response, 200)
    assert response.json() == before.json()
    assert response.json()["completedAt"] is not None


async def test_empty_patch_is_forbidden_for_a_non_assignee_member(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    owner, organizer, event = await owner_event(db_session)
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
    member = await login(client, db_session, clock)
    await factories.create_membership(
        db_session,
        organizer,
        member,
        role=OrganizerRole.MEMBER,
    )

    response = await client.patch(
        f"/api/v1/events/{event.id}/tasks/{task.id}",
        json={},
    )

    assert_response(response, 403)
    assert response.json()["error"]["code"] == "task_access_denied"


async def test_empty_patch_is_a_noop_for_a_manager(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    owner, _, event = await managed_event(client, db_session, clock)
    task = await factories.create_task(db_session, event, created_by=owner)
    url = f"/api/v1/events/{event.id}/tasks/{task.id}"
    before = await client.get(url)
    assert_response(before, 200)

    response = await client.patch(url, json={})

    assert_response(response, 200)
    assert response.json() == before.json()


async def test_empty_patch_by_assignee_on_cancelled_event_is_conflict(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    owner, _, event = await owner_event(db_session, status=EventStatus.CANCELLED)
    assignee = await login(client, db_session, clock)
    await factories.create_event_staff(db_session, event, assignee, role=EventRole.STAFF)
    task = await factories.create_task(
        db_session,
        event,
        created_by=owner,
        assignee=assignee,
    )

    response = await client.patch(
        f"/api/v1/events/{event.id}/tasks/{task.id}",
        json={},
    )

    assert_response(response, 409)
    assert response.json()["error"]["code"] == "event_cancelled"


@pytest.mark.parametrize("title", ["", "   ", "x" * 201])
async def test_create_validates_the_title(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
    title: str,
) -> None:
    _, _, event = await managed_event(client, db_session, clock)

    response = await client.post(
        f"/api/v1/events/{event.id}/tasks",
        json=task_payload(title=title),
    )

    assert_response(response, 422)


async def test_create_validates_priority_and_due_at(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    _, _, event = await managed_event(client, db_session, clock)

    unknown_priority = await client.post(
        f"/api/v1/events/{event.id}/tasks",
        json=task_payload(priority="EXTREME"),
    )
    assert_response(unknown_priority, 422)

    naive_due_at = await client.post(
        f"/api/v1/events/{event.id}/tasks",
        json=task_payload(dueAt="2026-05-01T09:00:00"),
    )
    assert_response(naive_due_at, 422)


async def test_patch_validates_unknown_status(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    owner, _, event = await managed_event(client, db_session, clock)
    task = await factories.create_task(db_session, event, created_by=owner)

    response = await client.patch(
        f"/api/v1/events/{event.id}/tasks/{task.id}",
        json={"status": "ARCHIVED"},
    )

    assert_response(response, 422)


async def test_create_rejects_an_unknown_assignee(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    _, _, event = await managed_event(client, db_session, clock)

    response = await client.post(
        f"/api/v1/events/{event.id}/tasks",
        json=task_payload(assigneeId=str(uuid4())),
    )

    assert_response(response, 404)
    assert response.json()["error"]["code"] == "assignee_not_found"


async def test_create_rejects_an_inactive_assignee(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    _, _, event = await managed_event(client, db_session, clock)
    inactive = await factories.create_user(
        db_session,
        email=f"inactive-{uuid4().hex[:8]}@example.com",
        status=UserStatus.PENDING,
    )

    response = await client.post(
        f"/api/v1/events/{event.id}/tasks",
        json=task_payload(assigneeId=str(inactive.id)),
    )

    assert_response(response, 422)
    assert response.json()["error"]["code"] == "assignee_unavailable"


async def test_agenda_item_must_belong_to_the_event(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    owner, organizer, event = await managed_event(client, db_session, clock)
    other = await factories.create_event(
        db_session,
        organizer=organizer,
        created_by=owner,
    )
    other_item = await factories.create_agenda_item(db_session, other)

    response = await client.post(
        f"/api/v1/events/{event.id}/tasks",
        json=task_payload(agendaItemId=str(other_item.id)),
    )

    assert_response(response, 404)
    assert response.json()["error"]["code"] == "agenda_item_not_found"


async def test_create_accepts_a_valid_assignee_and_agenda_item(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    _, _, event = await managed_event(client, db_session, clock)
    assignee = await factories.create_user(
        db_session,
        email=f"assignee-{uuid4().hex[:8]}@example.com",
    )
    agenda_item = await factories.create_agenda_item(db_session, event)

    response = await client.post(
        f"/api/v1/events/{event.id}/tasks",
        json=task_payload(
            assigneeId=str(assignee.id),
            agendaItemId=str(agenda_item.id),
        ),
    )

    assert_response(response, 201)
    body = response.json()
    assert body["assigneeId"] == str(assignee.id)
    assert body["agendaItemId"] == str(agenda_item.id)
    assert body["status"] == "TODO"


@pytest.mark.parametrize("field", ["title", "status", "priority"])
async def test_explicit_null_for_required_fields_returns_422(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
    field: str,
) -> None:
    owner, _, event = await managed_event(client, db_session, clock)
    task = await factories.create_task(db_session, event, created_by=owner)

    response = await client.patch(
        f"/api/v1/events/{event.id}/tasks/{task.id}",
        json={field: None},
    )

    assert_response(response, 422)


async def test_unknown_event_returns_404(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    await managed_event(client, db_session, clock)
    missing_event_id = uuid4()

    created = await client.post(
        f"/api/v1/events/{missing_event_id}/tasks",
        json=task_payload(),
    )
    assert_response(created, 404)
    assert created.json()["error"]["code"] == "event_not_found"

    listed = await client.get(f"/api/v1/events/{missing_event_id}/tasks")
    assert_response(listed, 404)
    assert listed.json()["error"]["code"] == "event_not_found"

    fetched = await client.get(f"/api/v1/events/{missing_event_id}/tasks/{uuid4()}")
    assert_response(fetched, 404)
    assert fetched.json()["error"]["code"] == "event_not_found"
