from httpx import AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agenda.enums import AgendaItemType
from app.agenda.models import AgendaItem, Session, SessionSpeaker, Speaker, TimeSlot, Track
from app.core.enums import Language
from app.core.security import password_matches
from app.db.base import Base
from app.events.enums import EventStatus, EventVisibility, PerkCategory
from app.events.models import Event, EventPerk, Room, Venue
from app.notifications.enums import AnnouncementAudience
from app.notifications.models import EventAnnouncement
from app.organizers.enums import EventRole
from app.organizers.models import EventStaff, Organizer, OrganizerMembership
from app.participation.enums import RegistrationStatus
from app.participation.models import AgendaSelection, EventRegistration
from app.seed import DEMO_PASSWORD, DRAFT_EVENT_SLUG, PUBLISHED_EVENT_SLUG, SEED_AT, seed
from app.tasks.enums import TaskStatus
from app.tasks.models import Task
from app.users.models import GlobalRole, User, UserStatus
from tests.utils import assert_response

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
    EventAnnouncement,
    AgendaSelection,
)

_EXPECTED_COUNTS: dict[str, int] = {
    "users": 7,
    "organizers": 1,
    "organizer_memberships": 3,
    "venues": 1,
    "rooms": 4,
    "events": 2,
    "tracks": 3,
    "speakers": 6,
    "agenda_items": 9,
    "time_slots": 9,
    "sessions": 5,
    "session_speakers": 6,
    "event_perks": 8,
    "tasks": 4,
    "event_registrations": 4,
    "event_staff": 2,
    "event_announcements": 1,
    "agenda_selections": 1,
}


async def _count(session: AsyncSession, model: type[Base]) -> int:
    return await session.scalar(select(func.count()).select_from(model)) or 0


async def _counts(session: AsyncSession) -> dict[str, int]:
    return {model.__tablename__: await _count(session, model) for model in _TABLES}


async def test_seed_is_idempotent(db_session: AsyncSession) -> None:
    await seed(db_session)
    first = await _counts(db_session)

    assert first == _EXPECTED_COUNTS

    await seed(db_session)
    second = await _counts(db_session)

    assert second == first


async def test_seed_publishes_a_complete_conference(db_session: AsyncSession) -> None:
    await seed(db_session)

    event = await db_session.scalar(select(Event).where(Event.slug == PUBLISHED_EVENT_SLUG))
    assert event is not None
    assert event.status == EventStatus.PUBLISHED
    assert event.visibility == EventVisibility.PUBLIC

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

    admin = await db_session.scalar(select(User).where(User.email == "admin@demo.telekom.test"))

    assert admin is not None
    assert admin.global_role == GlobalRole.ADMIN
    assert admin.status == UserStatus.ACTIVE
    assert admin.password_hash is not None
    assert password_matches(DEMO_PASSWORD, admin.password_hash)


async def test_seed_creates_attendee_registrations_and_on_site_staff(
    db_session: AsyncSession,
) -> None:
    await seed(db_session)

    event_id = await db_session.scalar(select(Event.id).where(Event.slug == PUBLISHED_EVENT_SLUG))
    assert event_id is not None

    attendee_rows = (
        await db_session.execute(
            select(EventRegistration, User)
            .join(User, User.id == EventRegistration.user_id)
            .where(EventRegistration.event_id == event_id)
            .order_by(EventRegistration.pass_code)
        )
    ).all()
    assert len(attendee_rows) == 4

    pass_codes = [registration.pass_code for registration, _ in attendee_rows]
    assert pass_codes == ["DT-DEMO-0001", "DT-DEMO-0002", "DT-DEMO-0003", "DT-DEMO-0004"]
    assert len(set(pass_codes)) == 4

    registrations = {user.email: registration for registration, user in attendee_rows}
    expected_registrations = {
        "attendee1@demo.telekom.test": (RegistrationStatus.ATTENDED, SEED_AT),
        "attendee2@demo.telekom.test": (RegistrationStatus.ATTENDED, SEED_AT),
        "attendee3@demo.telekom.test": (RegistrationStatus.CONFIRMED, None),
        "attendee4@demo.telekom.test": (RegistrationStatus.CONFIRMED, None),
    }
    assert set(registrations) == set(expected_registrations)
    for email, (status, checked_in_at) in expected_registrations.items():
        registration = registrations[email]
        assert registration.status == status
        assert registration.checked_in_at == checked_in_at
        assert registration.created_at == SEED_AT

    attendee_users = {user.email: user for _, user in attendee_rows}
    assert {user.name for user in attendee_users.values()} == {
        "Jonas Lindner",
        "Mira Novak",
        "Alex Müller",
        "Sofia Rossi",
    }
    for user in attendee_users.values():
        assert user.status == UserStatus.ACTIVE
        assert user.email_verified_at == SEED_AT
        assert user.locale == Language.EN
        assert user.timezone == "Europe/Berlin"
        assert user.password_hash is not None
        assert password_matches(DEMO_PASSWORD, user.password_hash)

    staff_rows = (
        await db_session.execute(
            select(EventStaff, User)
            .join(User, User.id == EventStaff.user_id)
            .where(EventStaff.event_id == event_id)
        )
    ).all()
    staff = {user.email: event_staff for event_staff, user in staff_rows}
    assert set(staff) == {"lead@demo.telekom.test", "staff@demo.telekom.test"}

    lead_staff = staff["lead@demo.telekom.test"]
    assert lead_staff.role == EventRole.LEAD
    assert lead_staff.role_label == "Event Lead"
    assert lead_staff.since == SEED_AT
    assert lead_staff.checked_in_at == SEED_AT

    desk_staff = staff["staff@demo.telekom.test"]
    assert desk_staff.role == EventRole.STAFF
    assert desk_staff.role_label == "Check-in Desk"
    assert desk_staff.since == SEED_AT
    assert desk_staff.checked_in_at is None

    announcements = (
        await db_session.scalars(
            select(EventAnnouncement).where(EventAnnouncement.event_id == event_id)
        )
    ).all()
    assert len(announcements) == 1
    announcement = announcements[0]
    admin = await db_session.scalar(select(User).where(User.email == "admin@demo.telekom.test"))
    assert admin is not None
    assert announcement.created_by_id == admin.id
    assert announcement.title == "Welcome to the Tech Summit"
    assert announcement.audience == AnnouncementAudience.ALL_REGISTERED
    assert announcement.recipient_count == 4
    assert announcement.sent_at == SEED_AT
    assert "check-in desk" in announcement.body

    selections = (
        await db_session.execute(
            select(AgendaSelection, AgendaItem)
            .join(AgendaItem, AgendaItem.id == AgendaSelection.agenda_item_id)
            .join(User, User.id == AgendaSelection.user_id)
            .where(User.email == "attendee1@demo.telekom.test")
        )
    ).all()
    assert len(selections) == 1
    selection, agenda_item = selections[0]
    assert agenda_item.title == "Opening keynote: networks that think"
    assert selection.created_at == SEED_AT


async def test_seed_restores_missing_child_rows_without_duplicating(
    db_session: AsyncSession,
) -> None:
    await seed(db_session)
    first = await _counts(db_session)

    link = await db_session.scalar(
        select(SessionSpeaker).order_by(SessionSpeaker.session_id, SessionSpeaker.speaker_id)
    )
    perk = await db_session.scalar(select(EventPerk).order_by(EventPerk.position))
    assert link is not None
    assert perk is not None
    link_key = (link.session_id, link.speaker_id)
    perk_id = perk.id

    await db_session.delete(link)
    await db_session.delete(perk)
    await db_session.flush()

    assert await db_session.get(SessionSpeaker, link_key) is None
    assert await db_session.get(EventPerk, perk_id) is None

    await seed(db_session)

    assert await _counts(db_session) == first
    assert await db_session.get(SessionSpeaker, link_key) is not None
    assert await db_session.get(EventPerk, perk_id) is not None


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
