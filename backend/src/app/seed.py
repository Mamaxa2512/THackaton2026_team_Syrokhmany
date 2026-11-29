"""Provision deterministic demo data for local development.

This is a development/provisioning CLI and deliberately sits outside the
request-path service/repository layering. Run it with
`uv run python -m app.seed` from `backend/src`. Every row gets a deterministic
UUID and is inserted only when it is missing, so the command is safe to re-run
against the same database.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any
from uuid import NAMESPACE_URL, UUID, uuid5
from zoneinfo import ZoneInfo

from sqlalchemy.ext.asyncio import AsyncSession

import app.db.models  # noqa: F401  # register every mapper before relationships resolve
from app.agenda.enums import AgendaItemType, SessionFormat, SessionStatus, SpeakerRole
from app.agenda.models import AgendaItem, Session, SessionSpeaker, Speaker, TimeSlot, Track
from app.core.enums import Language
from app.core.security import hash_password
from app.db.base import Base
from app.db.session import get_engine, get_sessionmaker
from app.events.enums import EventStatus, EventType, EventVisibility, PerkCategory
from app.events.models import Event, EventPerk, Room, Venue
from app.notifications.enums import AnnouncementAudience
from app.notifications.models import EventAnnouncement
from app.organizers.enums import EventRole, MembershipStatus, OrganizerRole, OrgStatus
from app.organizers.models import EventStaff, Organizer, OrganizerMembership
from app.participation.enums import RegistrationStatus
from app.participation.models import AgendaSelection, EventRegistration
from app.tasks.enums import TaskPriority, TaskStatus
from app.tasks.models import Task
from app.users.models import GlobalRole, User, UserStatus

DEMO_PASSWORD = "Demo1234!"

EVENT_TIMEZONE_NAME = "Europe/Berlin"
EVENT_TIMEZONE = ZoneInfo(EVENT_TIMEZONE_NAME)
SEED_AT = datetime(2026, 1, 15, 9, 0, tzinfo=UTC)

PUBLISHED_EVENT_SLUG = "telekom-tech-summit-2027"
DRAFT_EVENT_SLUG = "telekom-cloud-workshop-2027"

_USERS: tuple[tuple[str, str, str, GlobalRole], ...] = (
    ("admin", "admin@demo.telekom.test", "Ada Admin", GlobalRole.ADMIN),
    ("lead", "lead@demo.telekom.test", "Lea Lead", GlobalRole.USER),
    ("staff", "staff@demo.telekom.test", "Sam Staff", GlobalRole.USER),
    ("attendee1", "attendee1@demo.telekom.test", "Jonas Lindner", GlobalRole.USER),
    ("attendee2", "attendee2@demo.telekom.test", "Mira Novak", GlobalRole.USER),
    ("attendee3", "attendee3@demo.telekom.test", "Alex Müller", GlobalRole.USER),
    ("attendee4", "attendee4@demo.telekom.test", "Sofia Rossi", GlobalRole.USER),
)

_MEMBERSHIPS: tuple[tuple[str, str, OrganizerRole], ...] = (
    ("admin", "admin", OrganizerRole.OWNER),
    ("lead", "lead", OrganizerRole.MANAGER),
    ("staff", "staff", OrganizerRole.MEMBER),
)

_ROOMS: tuple[tuple[str, str, str, int, float, float], ...] = (
    ("innovation-stage", "Innovation Stage", "1", 300, 0.35, 0.42),
    ("t-reso", "T-Reso", "1", 120, 0.62, 0.28),
    ("t-labs", "T-Labs", "2", 60, 0.24, 0.68),
    ("workshop-room", "Workshop Room", "2", 40, 0.74, 0.62),
)

_TRACKS: tuple[tuple[str, str, str], ...] = (
    ("ai-data", "AI & Data", "#2563EB"),
    ("cloud-networks", "Cloud & Networks", "#0F766E"),
    ("culture-people", "Culture & People", "#D97706"),
)

_SPEAKERS: tuple[tuple[str, str, str, str, dict[str, str]], ...] = (
    (
        "lena-hoffmann",
        "Dr. Lena Hoffmann",
        "Head of AI Networks at Telekom Innovation Laboratories, working on self-optimising "
        "mobile networks.",
        "Telekom Innovation Laboratories",
        {"profile": "https://example.com/speakers/lena-hoffmann"},
    ),
    (
        "miguel-santos",
        "Miguel Santos",
        "Principal cloud architect who moved core telco workloads onto Kubernetes.",
        "Telekom Cloud Services",
        {"profile": "https://example.com/speakers/miguel-santos"},
    ),
    (
        "aisha-rahman",
        "Aisha Rahman",
        "Product lead for inclusive design, focused on accessibility and multilingual journeys.",
        "Telekom Consumer Products",
        {"profile": "https://example.com/speakers/aisha-rahman"},
    ),
    (
        "jonas-weber",
        "Jonas Weber",
        "Machine learning engineer building generative AI services and their guardrails.",
        "Telekom AI Lab",
        {"profile": "https://example.com/speakers/jonas-weber"},
    ),
    (
        "sofia-petrova",
        "Sofia Petrova",
        "Operations engineer automating network rollout and incident response.",
        "Telekom Network Operations",
        {"profile": "https://example.com/speakers/sofia-petrova"},
    ),
    (
        "nina-braun",
        "Nina Braun",
        "Moderator and culture advocate, hosting conversations on people and technology.",
        "Telekom People & Culture",
        {"profile": "https://example.com/speakers/nina-braun"},
    ),
)

_AGENDA: tuple[tuple[str, str, AgendaItemType, int, int, int, int], ...] = (
    ("registration", "Registration & coffee", AgendaItemType.LOGISTICS, 9, 0, 9, 30),
    (
        "opening-keynote",
        "Opening keynote: networks that think",
        AgendaItemType.MAIN_PROGRAM,
        9,
        30,
        10,
        15,
    ),
    ("ai-at-scale", "AI at network scale", AgendaItemType.SESSION, 10, 30, 11, 15),
    (
        "cloud-native-telco",
        "Building the cloud-native telco",
        AgendaItemType.SESSION,
        11,
        30,
        12,
        15,
    ),
    ("lunch", "Lunch & networking", AgendaItemType.BREAK, 12, 15, 13, 15),
    (
        "inclusive-products",
        "Designing inclusive products",
        AgendaItemType.SESSION,
        13,
        15,
        14,
        0,
    ),
    (
        "prompt-to-production",
        "Workshop: from prompt to production",
        AgendaItemType.SESSION,
        14,
        15,
        15,
        0,
    ),
    ("zero-touch-operations", "Zero-touch operations", AgendaItemType.SESSION, 15, 15, 16, 0),
    ("closing", "Closing & networking", AgendaItemType.NETWORKING, 16, 15, 17, 0),
)

# Only agenda items of type SESSION may own a Session row (see agenda service).
_SESSIONS: dict[str, tuple[str, SessionFormat, str, str, tuple[tuple[str, SpeakerRole], ...]]] = {
    "ai-at-scale": (
        "How AI models optimise radio access and predict network demand in real time.",
        SessionFormat.TALK,
        "ai-data",
        "innovation-stage",
        (("lena-hoffmann", SpeakerRole.SPEAKER),),
    ),
    "cloud-native-telco": (
        "Lessons from rebuilding core network services on cloud-native infrastructure.",
        SessionFormat.TALK,
        "cloud-networks",
        "t-reso",
        (("miguel-santos", SpeakerRole.SPEAKER),),
    ),
    "inclusive-products": (
        "A panel on accessibility, language and inclusive design in consumer products.",
        SessionFormat.PANEL,
        "culture-people",
        "t-labs",
        (
            ("aisha-rahman", SpeakerRole.SPEAKER),
            ("nina-braun", SpeakerRole.MODERATOR),
        ),
    ),
    "prompt-to-production": (
        "Hands-on workshop: taking a generative AI prototype into a production service.",
        SessionFormat.WORKSHOP,
        "ai-data",
        "workshop-room",
        (("jonas-weber", SpeakerRole.SPEAKER),),
    ),
    "zero-touch-operations": (
        "Automation and closed-loop operations for networks that run themselves.",
        SessionFormat.TALK,
        "cloud-networks",
        "t-reso",
        (("sofia-petrova", SpeakerRole.SPEAKER),),
    ),
}


@dataclass(frozen=True)
class _PerkSpec:
    key: str
    category: PerkCategory
    name: str
    description: str
    location_note: str
    sizes: list[str] | None = None
    available_from: datetime | None = None
    available_until: datetime | None = None


_PERKS: tuple[_PerkSpec, ...] = (
    _PerkSpec(
        "summit-hoodie",
        PerkCategory.MERCH,
        "Summit hoodie",
        "Organic cotton hoodie with the 2027 summit print.",
        "Merch desk, ground-floor foyer",
        sizes=["S", "M", "L", "XL"],
    ),
    _PerkSpec(
        "sticker-pack",
        PerkCategory.MERCH,
        "Sticker pack",
        "Limited set of network- and AI-themed stickers.",
        "Merch desk, ground-floor foyer",
    ),
    _PerkSpec(
        "barista-coffee",
        PerkCategory.DRINK,
        "Barista coffee",
        "Flat white, cappuccino or espresso, made to order.",
        "Coffee bar, ground-floor lounge",
    ),
    _PerkSpec(
        "craft-lemonade",
        PerkCategory.DRINK,
        "Craft lemonade",
        "Seasonal lemonades, including a sugar-free option.",
        "Coffee bar, ground-floor lounge",
    ),
    _PerkSpec(
        "lunch-buffet",
        PerkCategory.FOOD,
        "Lunch buffet",
        "Vegetarian, vegan and local dishes; allergen labels at the counter.",
        "Innovation Stage foyer",
        available_from=datetime(2027, 5, 20, 12, 15, tzinfo=EVENT_TIMEZONE),
        available_until=datetime(2027, 5, 20, 13, 15, tzinfo=EVENT_TIMEZONE),
    ),
    _PerkSpec(
        "snack-cart",
        PerkCategory.FOOD,
        "Afternoon snack cart",
        "Pretzels, fruit and pastries between sessions.",
        "First-floor corridor",
    ),
    _PerkSpec(
        "charging-station",
        PerkCategory.SERVICE,
        "Device charging station",
        "Lockers with USB-C and power sockets; bring your own cable.",
        "Next to the Innovation Stage entrance",
    ),
    _PerkSpec(
        "career-photo",
        PerkCategory.SERVICE,
        "Career photo corner",
        "Free professional headshots for your Telekom profile.",
        "T-Labs, second floor",
    ),
)


@dataclass(frozen=True)
class _TaskSpec:
    key: str
    title: str
    description: str
    status: TaskStatus
    priority: TaskPriority
    due_at: datetime
    assignee: str
    completed_at: datetime | None = None


_TASKS: tuple[_TaskSpec, ...] = (
    _TaskSpec(
        "speaker-travel",
        "Confirm speaker travel arrangements",
        "Book rail tickets and hotel rooms for all confirmed speakers.",
        TaskStatus.TODO,
        TaskPriority.NORMAL,
        datetime(2027, 5, 10, 17, 0, tzinfo=EVENT_TIMEZONE),
        "lead",
    ),
    _TaskSpec(
        "room-signage",
        "Finalize room signage and floor plan",
        "Print directional signage and update the on-site floor plan.",
        TaskStatus.IN_PROGRESS,
        TaskPriority.HIGH,
        datetime(2027, 5, 17, 12, 0, tzinfo=EVENT_TIMEZONE),
        "staff",
    ),
    _TaskSpec(
        "catering-headcount",
        "Approve catering headcount with the venue",
        "Waiting for the venue to confirm capacity for the final attendee count.",
        TaskStatus.BLOCKED,
        TaskPriority.URGENT,
        datetime(2027, 5, 5, 17, 0, tzinfo=EVENT_TIMEZONE),
        "lead",
    ),
    _TaskSpec(
        "volunteer-call",
        "Publish the volunteer call",
        "Publish the call for student volunteers on the internal channels.",
        TaskStatus.DONE,
        TaskPriority.LOW,
        datetime(2027, 3, 1, 17, 0, tzinfo=EVENT_TIMEZONE),
        "staff",
        completed_at=datetime(2027, 2, 26, 10, 0, tzinfo=EVENT_TIMEZONE),
    ),
)


@dataclass(frozen=True)
class _RegistrationSpec:
    user_key: str
    pass_code: str
    status: RegistrationStatus
    checked_in: bool


_REGISTRATIONS: tuple[_RegistrationSpec, ...] = (
    _RegistrationSpec("attendee1", "DT-DEMO-0001", RegistrationStatus.ATTENDED, True),
    _RegistrationSpec("attendee2", "DT-DEMO-0002", RegistrationStatus.ATTENDED, True),
    _RegistrationSpec("attendee3", "DT-DEMO-0003", RegistrationStatus.CONFIRMED, False),
    _RegistrationSpec("attendee4", "DT-DEMO-0004", RegistrationStatus.CONFIRMED, False),
)


@dataclass(frozen=True)
class _EventStaffSpec:
    user_key: str
    role: EventRole
    role_label: str
    checked_in: bool


_EVENT_STAFF: tuple[_EventStaffSpec, ...] = (
    _EventStaffSpec("lead", EventRole.LEAD, "Event Lead", True),
    _EventStaffSpec("staff", EventRole.STAFF, "Check-in Desk", False),
)

_ANNOUNCEMENT_TITLE = "Welcome to the Tech Summit"
_ANNOUNCEMENT_BODY = (
    "Doors open at 08:30. Please have your pass code ready at the check-in desk in the "
    "ground-floor foyer. The opening keynote starts at 09:30 on the Innovation Stage, "
    "followed by a day of talks, panels and the hands-on AI workshop. Lunch is served "
    "from 12:15, and the closing session wraps up at 17:00."
)

_OPENING_KEYNOTE_KEY = "opening-keynote"


def _seed_id(key: str) -> UUID:
    return uuid5(NAMESPACE_URL, f"event-experience-seed:{key}")


def _berlin(year: int, month: int, day: int, hour: int, minute: int) -> datetime:
    return datetime(year, month, day, hour, minute, tzinfo=EVENT_TIMEZONE)


async def _insert_if_missing[ModelT: Base](
    session: AsyncSession,
    model: type[ModelT],
    identity: Any,
    **values: Any,
) -> None:
    """Insert a row unless a row with the same primary key already exists."""
    if await session.get(model, identity) is not None:
        return
    session.add(model(**values))


async def seed(session: AsyncSession) -> None:
    """Insert the demo dataset into the caller's transaction.

    The caller owns the transaction: this function never commits, rolls back,
    closes or opens a session.
    """
    user_ids: dict[str, UUID] = {}
    missing_users: list[tuple[str, str, str, GlobalRole]] = []
    for key, email, name, role in _USERS:
        user_id = _seed_id(f"user:{key}")
        user_ids[key] = user_id
        if await session.get(User, user_id) is None:
            missing_users.append((key, email, name, role))

    password_hash = hash_password(DEMO_PASSWORD) if missing_users else None
    for key, email, name, role in missing_users:
        user_id = user_ids[key]
        await _insert_if_missing(
            session,
            User,
            user_id,
            id=user_id,
            email=email,
            password_hash=password_hash,
            name=name,
            locale=Language.EN,
            timezone=EVENT_TIMEZONE_NAME,
            global_role=role,
            status=UserStatus.ACTIVE,
            email_verified_at=SEED_AT,
            notifications_enabled=True,
            created_at=SEED_AT,
        )

    organizer_id = _seed_id("organizer:telekom-event-crew")
    await _insert_if_missing(
        session,
        Organizer,
        organizer_id,
        id=organizer_id,
        name="Telekom Event Crew",
        slug="telekom-event-crew",
        description="The team behind Telekom's developer and innovation events.",
        status=OrgStatus.ACTIVE,
        created_at=SEED_AT,
    )

    for key, user_key, membership_role in _MEMBERSHIPS:
        membership_id = _seed_id(f"membership:{key}")
        await _insert_if_missing(
            session,
            OrganizerMembership,
            membership_id,
            id=membership_id,
            organizer_id=organizer_id,
            user_id=user_ids[user_key],
            role=membership_role,
            status=MembershipStatus.ACTIVE,
            since=SEED_AT,
        )

    venue_id = _seed_id("venue:telekom-campus-bonn")
    await _insert_if_missing(
        session,
        Venue,
        venue_id,
        id=venue_id,
        name="Telekom Campus Bonn",
        address="Friedrich-Ebert-Allee 140, 53113 Bonn",
    )

    room_ids: dict[str, UUID] = {}
    for key, name, floor, capacity, map_x, map_y in _ROOMS:
        room_id = _seed_id(f"room:{key}")
        room_ids[key] = room_id
        await _insert_if_missing(
            session,
            Room,
            room_id,
            id=room_id,
            venue_id=venue_id,
            name=name,
            floor=floor,
            capacity=capacity,
            map_x=map_x,
            map_y=map_y,
        )

    admin_id = user_ids["admin"]
    published_event_id = _seed_id(f"event:{PUBLISHED_EVENT_SLUG}")
    await _insert_if_missing(
        session,
        Event,
        published_event_id,
        id=published_event_id,
        slug=PUBLISHED_EVENT_SLUG,
        title="Telekom Tech Summit 2027",
        description=(
            "One day on AI, cloud-native networks and the people building them. "
            "Talks, panels and a hands-on workshop at the Telekom Campus Bonn."
        ),
        type=EventType.CONFERENCE,
        status=EventStatus.PUBLISHED,
        visibility=EventVisibility.PUBLIC,
        start_at=_berlin(2027, 5, 20, 9, 0),
        end_at=_berlin(2027, 5, 20, 17, 30),
        timezone=EVENT_TIMEZONE_NAME,
        default_language=Language.EN,
        registration_required=True,
        organizer_id=organizer_id,
        created_by_id=admin_id,
        venue_id=venue_id,
    )

    draft_event_id = _seed_id(f"event:{DRAFT_EVENT_SLUG}")
    await _insert_if_missing(
        session,
        Event,
        draft_event_id,
        id=draft_event_id,
        slug=DRAFT_EVENT_SLUG,
        title="Telekom Cloud Workshop 2027",
        description=(
            "A hands-on workshop on running telco workloads on Kubernetes, still in preparation."
        ),
        type=EventType.WORKSHOP,
        status=EventStatus.DRAFT,
        visibility=EventVisibility.PRIVATE,
        start_at=_berlin(2027, 9, 14, 10, 0),
        end_at=_berlin(2027, 9, 14, 16, 0),
        timezone=EVENT_TIMEZONE_NAME,
        default_language=Language.EN,
        registration_required=False,
        organizer_id=organizer_id,
        created_by_id=admin_id,
        venue_id=venue_id,
    )

    track_ids: dict[str, UUID] = {}
    for key, name, color in _TRACKS:
        track_id = _seed_id(f"track:{key}")
        track_ids[key] = track_id
        await _insert_if_missing(
            session,
            Track,
            track_id,
            id=track_id,
            event_id=published_event_id,
            name=name,
            color=color,
        )

    speaker_ids: dict[str, UUID] = {}
    for key, name, bio, company, links in _SPEAKERS:
        speaker_id = _seed_id(f"speaker:{key}")
        speaker_ids[key] = speaker_id
        await _insert_if_missing(
            session,
            Speaker,
            speaker_id,
            id=speaker_id,
            name=name,
            bio=bio,
            company=company,
            links=links,
        )

    for order, (key, title, item_type, start_hour, start_minute, end_hour, end_minute) in enumerate(
        _AGENDA
    ):
        agenda_item_id = _seed_id(f"agenda-item:{key}")
        await _insert_if_missing(
            session,
            AgendaItem,
            agenda_item_id,
            id=agenda_item_id,
            event_id=published_event_id,
            title=title,
            type=item_type,
            order=order,
        )

        time_slot_id = _seed_id(f"time-slot:{key}")
        await _insert_if_missing(
            session,
            TimeSlot,
            time_slot_id,
            id=time_slot_id,
            agenda_item_id=agenda_item_id,
            start_at=_berlin(2027, 5, 20, start_hour, start_minute),
            end_at=_berlin(2027, 5, 20, end_hour, end_minute),
            timezone=EVENT_TIMEZONE_NAME,
        )

        session_spec = _SESSIONS.get(key)
        if session_spec is None:
            continue
        description, session_format, track_key, room_key, speakers = session_spec
        await _insert_if_missing(
            session,
            Session,
            agenda_item_id,
            agenda_item_id=agenda_item_id,
            description=description,
            format=session_format,
            status=SessionStatus.SCHEDULED,
            language=Language.EN,
            room_id=room_ids[room_key],
            track_id=track_ids[track_key],
        )
        for speaker_key, speaker_role in speakers:
            speaker_id = speaker_ids[speaker_key]
            await _insert_if_missing(
                session,
                SessionSpeaker,
                (agenda_item_id, speaker_id),
                session_id=agenda_item_id,
                speaker_id=speaker_id,
                role=speaker_role,
            )

    for position, perk in enumerate(_PERKS):
        perk_id = _seed_id(f"perk:{perk.key}")
        await _insert_if_missing(
            session,
            EventPerk,
            perk_id,
            id=perk_id,
            event_id=published_event_id,
            category=perk.category,
            name=perk.name,
            description=perk.description,
            sizes=perk.sizes,
            location_note=perk.location_note,
            available_from=perk.available_from,
            available_until=perk.available_until,
            position=position,
            is_active=True,
            created_at=SEED_AT,
        )

    for task in _TASKS:
        task_id = _seed_id(f"task:{task.key}")
        await _insert_if_missing(
            session,
            Task,
            task_id,
            id=task_id,
            event_id=published_event_id,
            title=task.title,
            description=task.description,
            status=task.status,
            priority=task.priority,
            due_at=task.due_at,
            assignee_id=user_ids[task.assignee],
            created_by_id=admin_id,
            created_at=SEED_AT,
            completed_at=task.completed_at,
        )

    for registration_spec in _REGISTRATIONS:
        registration_id = _seed_id(
            f"event-registration:{PUBLISHED_EVENT_SLUG}:{registration_spec.user_key}"
        )
        await _insert_if_missing(
            session,
            EventRegistration,
            registration_id,
            id=registration_id,
            event_id=published_event_id,
            user_id=user_ids[registration_spec.user_key],
            pass_code=registration_spec.pass_code,
            status=registration_spec.status,
            created_at=SEED_AT,
            checked_in_at=SEED_AT if registration_spec.checked_in else None,
        )

    for staff_spec in _EVENT_STAFF:
        event_staff_id = _seed_id(f"event-staff:{PUBLISHED_EVENT_SLUG}:{staff_spec.user_key}")
        await _insert_if_missing(
            session,
            EventStaff,
            event_staff_id,
            id=event_staff_id,
            event_id=published_event_id,
            user_id=user_ids[staff_spec.user_key],
            role=staff_spec.role,
            role_label=staff_spec.role_label,
            since=SEED_AT,
            checked_in_at=SEED_AT if staff_spec.checked_in else None,
        )

    announcement_id = _seed_id(f"event-announcement:{PUBLISHED_EVENT_SLUG}:welcome")
    await _insert_if_missing(
        session,
        EventAnnouncement,
        announcement_id,
        id=announcement_id,
        event_id=published_event_id,
        created_by_id=admin_id,
        title=_ANNOUNCEMENT_TITLE,
        body=_ANNOUNCEMENT_BODY,
        audience=AnnouncementAudience.ALL_REGISTERED,
        recipient_count=len(_REGISTRATIONS),
        sent_at=SEED_AT,
        created_at=SEED_AT,
    )

    agenda_selection_id = _seed_id(
        f"agenda-selection:{PUBLISHED_EVENT_SLUG}:attendee1:{_OPENING_KEYNOTE_KEY}"
    )
    await _insert_if_missing(
        session,
        AgendaSelection,
        agenda_selection_id,
        id=agenda_selection_id,
        user_id=user_ids["attendee1"],
        agenda_item_id=_seed_id(f"agenda-item:{_OPENING_KEYNOTE_KEY}"),
        created_at=SEED_AT,
    )


async def _run() -> None:
    try:
        async with get_sessionmaker()() as session:
            async with session.begin():
                await seed(session)
    finally:
        await get_engine().dispose()
        get_engine.cache_clear()
        get_sessionmaker.cache_clear()


def main() -> None:
    asyncio.run(_run())
    print(
        "Demo data ready.\n"
        "  users: admin@demo.telekom.test, lead@demo.telekom.test, staff@demo.telekom.test\n"
        "  attendees: attendee1..4@demo.telekom.test\n"
        f"  password: {DEMO_PASSWORD}\n"
        f"  events: {PUBLISHED_EVENT_SLUG} (published), {DRAFT_EVENT_SLUG} (draft)"
    )


if __name__ == "__main__":
    main()
