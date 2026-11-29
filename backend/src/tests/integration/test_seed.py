from datetime import UTC, datetime, timedelta

from httpx import AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agenda.enums import AgendaItemType
from app.agenda.models import AgendaItem, Session, SessionSpeaker, Speaker, TimeSlot, Track
from app.core.security import password_matches
from app.db.base import Base
from app.events.enums import EventStatus, EventVisibility, PerkCategory
from app.events.models import Event, EventPerk, Room, Venue
from app.notifications.models import EventUpdate, EventUpdatePreference
from app.organizers.models import EventStaff, Organizer, OrganizerMembership
from app.participation.enums import RegistrationStatus
from app.participation.models import (
    AgendaSelection,
    EventExpectation,
    EventFeedback,
    EventQuestion,
    EventRegistration,
)
from app.seed import (
    DEMO_PASSWORD,
    DRAFT_EVENT_SLUG,
    EVENT_TIMEZONE_NAME,
    LIVE_EVENT_SLUG,
    PAST_EVENT_SLUG,
    PUBLISHED_EVENT_SLUG,
    seed,
)
from app.tasks.enums import TaskStatus
from app.tasks.models import Task
from app.users.models import GlobalRole, User, UserStatus
from tests.utils import assert_response, sign_in

_TABLES: tuple[type[Base], ...] = (
    User,
    Organizer,
    OrganizerMembership,
    Venue,
    Room,
    Event,
    Track,
    Speaker,
    AgendaItem,
    TimeSlot,
    Session,
    SessionSpeaker,
    EventPerk,
    Task,
    EventRegistration,
    EventStaff,
    AgendaSelection,
    EventFeedback,
    EventQuestion,
    EventExpectation,
    EventUpdate,
    EventUpdatePreference,
)


async def _count(session: AsyncSession, model: type[Base]) -> int:
    return await session.scalar(select(func.count()).select_from(model)) or 0


async def _counts(session: AsyncSession) -> dict[str, int]:
    return {model.__tablename__: await _count(session, model) for model in _TABLES}


async def test_seed_is_idempotent(db_session: AsyncSession) -> None:
    await seed(db_session)
    first = await _counts(db_session)

    await seed(db_session)
    second = await _counts(db_session)

    assert first == second
    assert all(count > 0 for count in first.values()), first


async def test_seed_publishes_a_complete_conference(db_session: AsyncSession) -> None:
    await seed(db_session)

    event = await db_session.scalar(select(Event).where(Event.slug == PUBLISHED_EVENT_SLUG))
    assert event is not None
    assert event.status == EventStatus.PUBLISHED
    assert event.visibility == EventVisibility.PUBLIC
    assert event.timezone == EVENT_TIMEZONE_NAME

    agenda_count = await db_session.scalar(
        select(func.count()).select_from(AgendaItem).where(AgendaItem.event_id == event.id)
    )
    assert agenda_count == 9

    items_without_slot = await db_session.scalar(
        select(func.count())
        .select_from(AgendaItem)
        .outerjoin(TimeSlot, TimeSlot.agenda_item_id == AgendaItem.id)
        .where(AgendaItem.event_id == event.id, TimeSlot.id.is_(None))
    )
    assert items_without_slot == 0

    session_count = await db_session.scalar(
        select(func.count())
        .select_from(Session)
        .join(AgendaItem, AgendaItem.id == Session.agenda_item_id)
        .where(AgendaItem.event_id == event.id)
    )
    assert session_count == 5

    session_speaker_count = await db_session.scalar(
        select(func.count())
        .select_from(SessionSpeaker)
        .join(Session, Session.agenda_item_id == SessionSpeaker.session_id)
        .join(AgendaItem, AgendaItem.id == Session.agenda_item_id)
        .where(AgendaItem.event_id == event.id)
    )
    assert session_speaker_count == 6

    perk_count = await db_session.scalar(
        select(func.count()).select_from(EventPerk).where(EventPerk.event_id == event.id)
    )
    assert perk_count == 8

    perks = (
        await db_session.scalars(select(EventPerk).where(EventPerk.event_id == event.id))
    ).all()
    assert {perk.category for perk in perks} >= {
        PerkCategory.MERCH,
        PerkCategory.DRINK,
        PerkCategory.FOOD,
        PerkCategory.SERVICE,
    }

    tasks = (await db_session.scalars(select(Task).where(Task.event_id == event.id))).all()
    assert {task.status for task in tasks} >= {
        TaskStatus.TODO,
        TaskStatus.IN_PROGRESS,
        TaskStatus.BLOCKED,
        TaskStatus.DONE,
    }


async def test_seed_migrates_legacy_demo_timezones(db_session: AsyncSession) -> None:
    await seed(db_session)

    event = await db_session.scalar(select(Event).where(Event.slug == PUBLISHED_EVENT_SLUG))
    assert event is not None
    time_slot = await db_session.scalar(
        select(TimeSlot)
        .join(AgendaItem, AgendaItem.id == TimeSlot.agenda_item_id)
        .where(AgendaItem.event_id == event.id)
        .order_by(TimeSlot.start_at)
    )
    assert time_slot is not None

    event.timezone = "Europe/Berlin"
    time_slot.timezone = "Europe/Berlin"
    await db_session.flush()

    await seed(db_session)

    assert event.timezone == EVENT_TIMEZONE_NAME
    assert time_slot.timezone == EVENT_TIMEZONE_NAME


async def test_seed_keeps_the_workshop_as_a_private_draft(db_session: AsyncSession) -> None:
    await seed(db_session)

    event = await db_session.scalar(select(Event).where(Event.slug == DRAFT_EVENT_SLUG))

    assert event is not None
    assert event.status == EventStatus.DRAFT
    assert event.visibility == EventVisibility.PRIVATE

    agenda_count = await db_session.scalar(
        select(func.count()).select_from(AgendaItem).where(AgendaItem.event_id == event.id)
    )
    assert agenda_count == 0

    perk_count = await db_session.scalar(
        select(func.count()).select_from(EventPerk).where(EventPerk.event_id == event.id)
    )
    assert perk_count == 0

    session_count = await db_session.scalar(
        select(func.count())
        .select_from(Session)
        .join(AgendaItem, AgendaItem.id == Session.agenda_item_id)
        .where(AgendaItem.event_id == event.id)
    )
    assert session_count == 0


async def test_seeded_admin_has_an_active_password_account(db_session: AsyncSession) -> None:
    await seed(db_session)

    admin = await db_session.scalar(select(User).where(User.email == "admin@example.com"))

    assert admin is not None
    assert admin.global_role == GlobalRole.ADMIN
    assert admin.status == UserStatus.ACTIVE
    assert admin.password_hash is not None
    assert password_matches(DEMO_PASSWORD, admin.password_hash)


async def test_seeded_attendee_and_staff_have_distinct_access(db_session: AsyncSession) -> None:
    await seed(db_session)

    attendee = await db_session.scalar(select(User).where(User.email == "attendee@example.com"))
    staff = await db_session.scalar(select(User).where(User.email == "staff@example.com"))

    assert attendee is not None
    assert attendee.status == UserStatus.ACTIVE
    assert attendee.password_hash is not None
    assert password_matches(DEMO_PASSWORD, attendee.password_hash)
    assert (
        await db_session.scalar(
            select(OrganizerMembership).where(OrganizerMembership.user_id == attendee.id)
        )
        is None
    )

    assert staff is not None
    assert staff.status == UserStatus.ACTIVE
    assert staff.password_hash is not None
    assert password_matches(DEMO_PASSWORD, staff.password_hash)
    assert (
        await db_session.scalar(
            select(OrganizerMembership).where(OrganizerMembership.user_id == staff.id)
        )
        is not None
    )


async def test_seed_repairs_legacy_reserved_demo_email(db_session: AsyncSession) -> None:
    await seed(db_session)
    admin = await db_session.scalar(select(User).where(User.email == "admin@example.com"))
    assert admin is not None

    admin.email = "admin@demo.telekom.test"
    await db_session.flush()

    await seed(db_session)

    assert admin.email == "admin@example.com"


async def test_seed_restores_missing_child_rows_without_duplicating(
    db_session: AsyncSession,
) -> None:
    await seed(db_session)
    first = await _counts(db_session)

    link = await db_session.scalar(
        select(SessionSpeaker).order_by(SessionSpeaker.session_id, SessionSpeaker.speaker_id)
    )
    perk = await db_session.scalar(select(EventPerk).order_by(EventPerk.position))
    speaker = await db_session.scalar(select(Speaker).where(Speaker.email.is_not(None)))
    session_row = await db_session.scalar(select(Session).where(Session.speech_text.is_not(None)))
    task = await db_session.scalar(select(Task).where(Task.agenda_item_id.is_not(None)))
    assert link is not None
    assert perk is not None
    assert speaker is not None
    assert session_row is not None
    assert task is not None
    link_key = (link.session_id, link.speaker_id)
    perk_id = perk.id

    await db_session.delete(link)
    await db_session.delete(perk)
    speaker.email = None
    session_row.speech_text = None
    task.agenda_item_id = None
    await db_session.flush()

    assert await db_session.get(SessionSpeaker, link_key) is None
    assert await db_session.get(EventPerk, perk_id) is None

    await seed(db_session)

    assert await _counts(db_session) == first
    assert await db_session.get(SessionSpeaker, link_key) is not None
    assert await db_session.get(EventPerk, perk_id) is not None
    assert speaker.email is not None
    assert session_row.speech_text is not None
    assert task.agenda_item_id is not None


async def test_only_session_items_own_a_session_row(db_session: AsyncSession) -> None:
    await seed(db_session)

    event_id = await db_session.scalar(select(Event.id).where(Event.slug == PUBLISHED_EVENT_SLUG))
    assert event_id is not None

    rows = (
        await db_session.execute(
            select(AgendaItem.type, func.count(Session.agenda_item_id))
            .outerjoin(Session, Session.agenda_item_id == AgendaItem.id)
            .where(AgendaItem.event_id == event_id)
            .group_by(AgendaItem.id, AgendaItem.type)
        )
    ).all()

    assert len(rows) == 9
    for item_type, session_count in rows:
        expected = 1 if item_type == AgendaItemType.SESSION else 0
        assert session_count == expected, (item_type, session_count)
    assert sum(1 for item_type, _ in rows if item_type == AgendaItemType.SESSION) == 5


async def test_seeded_published_event_is_served_by_the_public_api(
    db_session: AsyncSession,
    client: AsyncClient,
) -> None:
    await seed(db_session)

    response = await client.get(f"/api/v1/events/{PUBLISHED_EVENT_SLUG}")

    assert_response(response, 200)
    body = response.json()
    assert body["slug"] == PUBLISHED_EVENT_SLUG
    assert body["status"] == "PUBLISHED"
    assert body["visibility"] == "PUBLIC"

    agenda = body["agenda"]
    assert len(agenda) == 9
    assert all(item["timeSlot"]["startAt"] and item["timeSlot"]["endAt"] for item in agenda)

    session_entries = [item for item in agenda if item["format"] is not None]
    assert len(session_entries) == 5
    assert all(item["room"] is not None and item["track"] is not None for item in session_entries)
    assert sum(len(item["speakers"]) for item in session_entries) == 6

    assert len(body["perks"]) == 8

    draft_response = await client.get(f"/api/v1/events/{DRAFT_EVENT_SLUG}")
    assert_response(draft_response, 404)
    assert draft_response.json()["error"]["code"] == "not_found"


async def test_seed_creates_live_and_past_event_scenarios(db_session: AsyncSession) -> None:
    now = datetime(2026, 11, 29, 12, tzinfo=UTC)
    await seed(db_session, now=now)

    live_event = await db_session.scalar(select(Event).where(Event.slug == LIVE_EVENT_SLUG))
    past_event = await db_session.scalar(select(Event).where(Event.slug == PAST_EVENT_SLUG))
    assert live_event is not None
    assert past_event is not None
    assert live_event.start_at == now - timedelta(hours=1)
    assert live_event.end_at > now
    assert past_event.end_at < now

    live_items = (
        await db_session.scalars(select(AgendaItem).where(AgendaItem.event_id == live_event.id))
    ).all()
    past_items = (
        await db_session.scalars(select(AgendaItem).where(AgendaItem.event_id == past_event.id))
    ).all()
    assert len(live_items) == 4
    assert len(past_items) == 4

    event_registrations = (
        await db_session.scalars(
            select(EventRegistration).where(EventRegistration.event_id == live_event.id)
        )
    ).all()
    assert {registration.status for registration in event_registrations} == {
        RegistrationStatus.CONFIRMED,
        RegistrationStatus.ATTENDED,
    }


async def test_demo_user_can_check_in_attendee_and_manager_can_assign_task(
    db_session: AsyncSession,
    client: AsyncClient,
) -> None:
    now = datetime.now(UTC)
    await seed(db_session, now=now)

    live_event = await db_session.scalar(select(Event).where(Event.slug == LIVE_EVENT_SLUG))
    attendee = await db_session.scalar(select(User).where(User.email == "attendee@example.com"))
    volunteer = await db_session.scalar(select(User).where(User.email == "volunteer@example.com"))
    staff = await db_session.scalar(select(User).where(User.email == "staff@example.com"))
    lead = await db_session.scalar(select(User).where(User.email == "lead@example.com"))
    assert live_event is not None
    assert attendee is not None
    assert volunteer is not None
    assert staff is not None
    assert lead is not None

    registration = await db_session.scalar(
        select(EventRegistration).where(
            EventRegistration.event_id == live_event.id,
            EventRegistration.user_id == attendee.id,
        )
    )
    agenda_item = await db_session.scalar(
        select(AgendaItem).where(
            AgendaItem.event_id == live_event.id,
            AgendaItem.title == "Workshop: Build with the event API",
        )
    )
    assert registration is not None
    assert agenda_item is not None
    assert await db_session.scalar(
        select(EventStaff).where(
            EventStaff.event_id == live_event.id,
            EventStaff.user_id == volunteer.id,
        )
    )

    await sign_in(client, db_session, staff, now=now)
    check_in = await client.post(
        f"/api/v1/events/{live_event.id}/check-in",
        json={"passCode": registration.id.hex},
    )
    assert_response(check_in, 200)
    assert check_in.json()["record"]["status"] == RegistrationStatus.ATTENDED.value
    assert check_in.json()["alreadyCheckedIn"] is False
    assert registration.status == RegistrationStatus.ATTENDED
    assert registration.checked_in_at is not None

    await sign_in(client, db_session, lead, token="lead-session", now=now)
    created_task = await client.post(
        f"/api/v1/events/{live_event.id}/tasks",
        json={
            "title": "Coordinate the attendee follow-up",
            "assigneeId": str(volunteer.id),
            "agendaItemId": str(agenda_item.id),
        },
    )
    assert_response(created_task, 201)
    assert created_task.json()["assigneeId"] == str(volunteer.id)
    assert created_task.json()["agendaItemId"] == str(agenda_item.id)
    assert created_task.json()["agendaItemId"] == str(agenda_item.id)


async def test_seed_preserves_attendance_and_task_changes(db_session: AsyncSession) -> None:
    now = datetime.now(UTC)
    await seed(db_session, now=now)

    live_event = await db_session.scalar(select(Event).where(Event.slug == LIVE_EVENT_SLUG))
    attendee = await db_session.scalar(select(User).where(User.email == "attendee@example.com"))
    assert live_event is not None
    assert attendee is not None

    registration = await db_session.scalar(
        select(EventRegistration).where(
            EventRegistration.event_id == live_event.id,
            EventRegistration.user_id == attendee.id,
        )
    )
    task = await db_session.scalar(
        select(Task).where(
            Task.event_id == live_event.id,
            Task.title == "Prepare attendee check-in",
        )
    )
    assert registration is not None
    assert task is not None

    registration.status = RegistrationStatus.ATTENDED
    registration.checked_in_at = now
    task.status = TaskStatus.DONE
    task.completed_at = now
    await db_session.flush()

    await seed(db_session, now=now + timedelta(hours=1))

    assert registration.status == RegistrationStatus.ATTENDED
    assert registration.checked_in_at == now
    assert task.status == TaskStatus.DONE
    assert task.completed_at == now
