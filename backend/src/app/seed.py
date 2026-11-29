"""Provision deterministic demo data for local development.

This is a development/provisioning CLI and deliberately sits outside the
request-path service/repository layering. Run it with
`uv run python -m app.seed` from `backend/src`. Every row gets a deterministic
UUID and is inserted only when missing, so repeated runs preserve user changes.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import NAMESPACE_URL, UUID, uuid5
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

import app.db.models  # noqa: F401  # register every mapper before relationships resolve
from app.agenda.enums import AgendaItemType, SessionFormat, SessionStatus, SpeakerRole
from app.agenda.models import AgendaItem, Session, SessionSpeaker, Speaker, TimeSlot, Track
from app.core.config import get_settings
from app.core.enums import Language
from app.core.security import hash_password
from app.db.base import Base
from app.db.session import get_engine, get_sessionmaker
from app.events.enums import EventStatus, EventType, EventVisibility, PerkCategory
from app.events.models import Event, EventPerk, Room, Venue
from app.notifications.enums import EventUpdateAudience, EventUpdateChannel
from app.notifications.models import EventUpdate, EventUpdatePreference
from app.organizers.enums import EventRole, MembershipStatus, OrganizerRole, OrgStatus
from app.organizers.models import EventStaff, Organizer, OrganizerMembership
from app.participation.enums import RegistrationStatus
from app.participation.models import (
    AgendaSelection,
    EventExpectation,
    EventFeedback,
    EventQuestion,
    EventRegistration,
)
from app.tasks.enums import TaskPriority, TaskStatus
from app.tasks.models import Task
from app.users.models import GlobalRole, User, UserStatus

DEMO_PASSWORD = "Demo1234!"

EVENT_TIMEZONE_NAME = "Europe/Bratislava"
_LEGACY_EVENT_TIMEZONE_NAME = "Europe/Berlin"
EVENT_TIMEZONE = ZoneInfo(EVENT_TIMEZONE_NAME)
SEED_AT = datetime(2026, 1, 15, 9, 0, tzinfo=UTC)

PUBLISHED_EVENT_SLUG = "telekom-tech-summit-2027"
DRAFT_EVENT_SLUG = "telekom-cloud-workshop-2027"
LIVE_EVENT_SLUG = "telekom-ai-lab-live-demo"
PAST_EVENT_SLUG = "telekom-innovation-day-demo"

_USERS: tuple[tuple[str, str, str, GlobalRole], ...] = (
    ("admin", "admin@example.com", "Ada Admin", GlobalRole.ADMIN),
    ("lead", "lead@example.com", "Lea Lead", GlobalRole.USER),
    ("staff", "staff@example.com", "Sam Staff", GlobalRole.USER),
    ("attendee", "attendee@example.com", "Alex Attendee", GlobalRole.USER),
    ("attendee2", "attendee2@example.com", "Jamie Chen", GlobalRole.USER),
    ("volunteer", "volunteer@example.com", "Morgan Volunteer", GlobalRole.USER),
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

_SPEAKERS: tuple[tuple[str, str, str, str, str, dict[str, str]], ...] = (
    (
        "lena-hoffmann",
        "Dr. Lena Hoffmann",
        "lena.hoffmann@example.com",
        "Head of AI Networks at Telekom Innovation Laboratories, working on self-optimising "
        "mobile networks.",
        "Telekom Innovation Laboratories",
        {"profile": "https://example.com/speakers/lena-hoffmann"},
    ),
    (
        "miguel-santos",
        "Miguel Santos",
        "miguel.santos@example.com",
        "Principal cloud architect who moved core telco workloads onto Kubernetes.",
        "Telekom Cloud Services",
        {"profile": "https://example.com/speakers/miguel-santos"},
    ),
    (
        "aisha-rahman",
        "Aisha Rahman",
        "aisha.rahman@example.com",
        "Product lead for inclusive design, focused on accessibility and multilingual journeys.",
        "Telekom Consumer Products",
        {"profile": "https://example.com/speakers/aisha-rahman"},
    ),
    (
        "jonas-weber",
        "Jonas Weber",
        "jonas.weber@example.com",
        "Machine learning engineer building generative AI services and their guardrails.",
        "Telekom AI Lab",
        {"profile": "https://example.com/speakers/jonas-weber"},
    ),
    (
        "sofia-petrova",
        "Sofia Petrova",
        "sofia.petrova@example.com",
        "Operations engineer automating network rollout and incident response.",
        "Telekom Network Operations",
        {"profile": "https://example.com/speakers/sofia-petrova"},
    ),
    (
        "nina-braun",
        "Nina Braun",
        "nina.braun@example.com",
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

_SPEECH_TEXT: dict[str, str] = {
    "ai-at-scale": (
        "Good morning, everyone. A mobile network is a living system: traffic shifts by the "
        "minute, radio conditions change by the block, and demand is never perfectly "
        "predictable.\n\n"
        "Our goal is not to automate decisions blindly. We combine carefully bounded models with "
        "network measurements, clear confidence thresholds, and an operator in the loop. The "
        "system can recommend a handover or flag a congestion risk; engineers retain visibility "
        "into why that recommendation was made and can override it at any time.\n\n"
        "We begin with a small region, compare every recommendation against a stable baseline, "
        "and expand only when reliability and customer experience improve. That is how AI becomes "
        "useful infrastructure: measurable, explainable, and designed to fail safely."
    ),
    "cloud-native-telco": (
        "A cloud-native network is more than a collection of containers. It is an operating model "
        "that lets teams ship small changes, observe them, and recover quickly.\n\n"
        "We separate control and data planes, define resource budgets, and make every service "
        "observable from the first deployment. Automated tests cover configuration and failure "
        "modes, while progressive delivery limits the impact of a bad release.\n\n"
        "The lesson is to modernise incrementally. Start with one service and one clear measure "
        "of success, then let evidence—not fashion—guide the next migration."
    ),
}


@dataclass(frozen=True)
class _DemoAgendaSpec:
    key: str
    title: str
    item_type: AgendaItemType
    start_offset_minutes: int
    duration_minutes: int
    description: str | None = None
    session_format: SessionFormat | None = None
    session_status: SessionStatus = SessionStatus.SCHEDULED
    track_key: str | None = None
    room_key: str | None = None
    speaker_roles: tuple[tuple[str, SpeakerRole], ...] = ()
    speech_text: str | None = None


_LIVE_AGENDA: tuple[_DemoAgendaSpec, ...] = (
    _DemoAgendaSpec(
        "doors",
        "Doors open & networking",
        AgendaItemType.LOGISTICS,
        0,
        30,
    ),
    _DemoAgendaSpec(
        "trustworthy-ai",
        "Live demo: Trustworthy AI in the network",
        AgendaItemType.SESSION,
        45,
        60,
        "A live walkthrough of network optimisation with transparent safeguards.",
        SessionFormat.TALK,
        SessionStatus.LIVE,
        "ai",
        "innovation-stage",
        (("lena-hoffmann", SpeakerRole.SPEAKER),),
        _SPEECH_TEXT["ai-at-scale"],
    ),
    _DemoAgendaSpec(
        "build-with-api",
        "Workshop: Build with the event API",
        AgendaItemType.SESSION,
        120,
        60,
        "Pair with the team to build a small, observable event integration.",
        SessionFormat.WORKSHOP,
        SessionStatus.SCHEDULED,
        "ai",
        "workshop-room",
        (("jonas-weber", SpeakerRole.SPEAKER),),
    ),
    _DemoAgendaSpec(
        "community-close",
        "Community Q&A and close",
        AgendaItemType.NETWORKING,
        195,
        30,
    ),
)

_PAST_AGENDA: tuple[_DemoAgendaSpec, ...] = (
    _DemoAgendaSpec(
        "registration",
        "Welcome coffee",
        AgendaItemType.LOGISTICS,
        0,
        30,
    ),
    _DemoAgendaSpec(
        "innovation-keynote",
        "Keynote: Technology with purpose",
        AgendaItemType.SESSION,
        30,
        60,
        "A practical keynote on building inclusive digital services.",
        SessionFormat.TALK,
        SessionStatus.FINISHED,
        "innovation",
        "innovation-stage",
        (("aisha-rahman", SpeakerRole.SPEAKER),),
        "Technology earns trust when it works for people with different needs, "
        "languages and levels of access. We start by listening, test early with real "
        "participants, and make accessibility part of the definition of done.",
    ),
    _DemoAgendaSpec(
        "future-panel",
        "Panel: The next decade of connected services",
        AgendaItemType.SESSION,
        105,
        60,
        "A moderated discussion about responsible, useful connected services.",
        SessionFormat.PANEL,
        SessionStatus.FINISHED,
        "innovation",
        "t-reso",
        (
            ("miguel-santos", SpeakerRole.SPEAKER),
            ("nina-braun", SpeakerRole.MODERATOR),
        ),
    ),
    _DemoAgendaSpec(
        "closing",
        "Closing & networking",
        AgendaItemType.NETWORKING,
        180,
        30,
    ),
)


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
    agenda_item_key: str | None = None


_TASKS: tuple[_TaskSpec, ...] = (
    _TaskSpec(
        "speaker-travel",
        "Confirm speaker travel arrangements",
        "Book rail tickets and hotel rooms for all confirmed speakers.",
        TaskStatus.TODO,
        TaskPriority.NORMAL,
        datetime(2027, 5, 10, 17, 0, tzinfo=EVENT_TIMEZONE),
        "lead",
        agenda_item_key="opening-keynote",
    ),
    _TaskSpec(
        "room-signage",
        "Finalize room signage and floor plan",
        "Print directional signage and update the on-site floor plan.",
        TaskStatus.IN_PROGRESS,
        TaskPriority.HIGH,
        datetime(2027, 5, 17, 12, 0, tzinfo=EVENT_TIMEZONE),
        "staff",
        agenda_item_key="registration",
    ),
    _TaskSpec(
        "catering-headcount",
        "Approve catering headcount with the venue",
        "Waiting for the venue to confirm capacity for the final attendee count.",
        TaskStatus.BLOCKED,
        TaskPriority.URGENT,
        datetime(2027, 5, 5, 17, 0, tzinfo=EVENT_TIMEZONE),
        "lead",
        agenda_item_key="lunch",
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
        agenda_item_key="closing",
    ),
)


def _seed_id(key: str) -> UUID:
    return uuid5(NAMESPACE_URL, f"event-experience-seed:{key}")


def _event_local_time(year: int, month: int, day: int, hour: int, minute: int) -> datetime:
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


async def _upsert_demo_row[ModelT: Base](
    session: AsyncSession,
    model: type[ModelT],
    identity: Any,
    **values: Any,
) -> None:
    """Insert a demo row or refresh only the fields supplied by the caller."""
    row = await session.get(model, identity)
    if row is None:
        session.add(model(**values))
        return
    for field, value in values.items():
        setattr(row, field, value)


async def _seed_agenda(
    session: AsyncSession,
    *,
    event_key: str,
    event_id: UUID,
    start_at: datetime,
    specs: tuple[_DemoAgendaSpec, ...],
    track_ids: dict[str, UUID],
    room_ids: dict[str, UUID],
    speaker_ids: dict[str, UUID],
    refresh_time_slots: bool = False,
) -> dict[str, UUID]:
    agenda_item_ids: dict[str, UUID] = {}
    for order, spec in enumerate(specs):
        row_key = f"{event_key}:{spec.key}"
        agenda_item_id = _seed_id(f"agenda-item:{row_key}")
        agenda_item_ids[spec.key] = agenda_item_id
        await _insert_if_missing(
            session,
            AgendaItem,
            agenda_item_id,
            id=agenda_item_id,
            event_id=event_id,
            title=spec.title,
            type=spec.item_type,
            order=order,
        )

        slot_values = {
            "id": _seed_id(f"time-slot:{row_key}"),
            "agenda_item_id": agenda_item_id,
            "start_at": start_at + timedelta(minutes=spec.start_offset_minutes),
            "end_at": start_at
            + timedelta(minutes=spec.start_offset_minutes + spec.duration_minutes),
            "timezone": EVENT_TIMEZONE_NAME,
        }
        if refresh_time_slots:
            await _upsert_demo_row(
                session,
                TimeSlot,
                slot_values["id"],
                **slot_values,
            )
        else:
            await _insert_if_missing(
                session,
                TimeSlot,
                slot_values["id"],
                **slot_values,
            )

        if spec.session_format is None:
            continue
        await _insert_if_missing(
            session,
            Session,
            agenda_item_id,
            agenda_item_id=agenda_item_id,
            description=spec.description,
            speech_text=spec.speech_text,
            format=spec.session_format,
            status=spec.session_status,
            language=Language.EN,
            room_id=room_ids[spec.room_key] if spec.room_key is not None else None,
            track_id=track_ids[spec.track_key] if spec.track_key is not None else None,
        )
        for speaker_key, speaker_role in spec.speaker_roles:
            speaker_id = speaker_ids[speaker_key]
            await _insert_if_missing(
                session,
                SessionSpeaker,
                (agenda_item_id, speaker_id),
                session_id=agenda_item_id,
                speaker_id=speaker_id,
                role=speaker_role,
            )
    return agenda_item_ids


async def seed(session: AsyncSession, *, now: datetime = SEED_AT) -> None:
    """Insert the demo dataset into the caller's transaction.

    The caller owns the transaction: this function never commits, rolls back,
    closes or opens a session. The live demo event is positioned around `now`.
    """
    user_ids: dict[str, UUID] = {}
    missing_users: list[tuple[str, str, str, GlobalRole]] = []
    for key, email, name, role in _USERS:
        user_id = _seed_id(f"user:{key}")
        user_ids[key] = user_id
        user = await session.get(User, user_id)
        if user is None:
            missing_users.append((key, email, name, role))
        elif user.email == f"{key}@demo.telekom.test":
            user.email = email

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
        start_at=_event_local_time(2027, 5, 20, 9, 0),
        end_at=_event_local_time(2027, 5, 20, 17, 30),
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
        start_at=_event_local_time(2027, 9, 14, 10, 0),
        end_at=_event_local_time(2027, 9, 14, 16, 0),
        timezone=EVENT_TIMEZONE_NAME,
        default_language=Language.EN,
        registration_required=False,
        organizer_id=organizer_id,
        created_by_id=admin_id,
        venue_id=venue_id,
    )

    live_event_id = _seed_id(f"event:{LIVE_EVENT_SLUG}")
    live_start_at = now - timedelta(hours=1)
    live_end_at = now + timedelta(hours=3)
    await _upsert_demo_row(
        session,
        Event,
        live_event_id,
        id=live_event_id,
        slug=LIVE_EVENT_SLUG,
        title="Telekom AI Lab: Live Demo",
        description=(
            "A live, hands-on event about trustworthy AI in the network, practical integrations, "
            "and the people building them."
        ),
        type=EventType.MEETUP,
        status=EventStatus.PUBLISHED,
        visibility=EventVisibility.PUBLIC,
        start_at=live_start_at,
        end_at=live_end_at,
        timezone=EVENT_TIMEZONE_NAME,
        default_language=Language.EN,
        registration_required=True,
        organizer_id=organizer_id,
        created_by_id=admin_id,
        venue_id=venue_id,
    )

    past_event_id = _seed_id(f"event:{PAST_EVENT_SLUG}")
    past_start_at = now - timedelta(days=30)
    await _insert_if_missing(
        session,
        Event,
        past_event_id,
        id=past_event_id,
        slug=PAST_EVENT_SLUG,
        title="Telekom Innovation Day — Demo Edition",
        description=(
            "A completed sample event with talks, a panel, attendee feedback, and follow-up "
            "questions."
        ),
        type=EventType.CONFERENCE,
        status=EventStatus.PUBLISHED,
        visibility=EventVisibility.PUBLIC,
        start_at=past_start_at,
        end_at=past_start_at + timedelta(hours=4),
        timezone=EVENT_TIMEZONE_NAME,
        default_language=Language.EN,
        registration_required=True,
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

    live_track_id = _seed_id(f"track:{LIVE_EVENT_SLUG}:ai")
    await _insert_if_missing(
        session,
        Track,
        live_track_id,
        id=live_track_id,
        event_id=live_event_id,
        name="AI & Responsible Innovation",
        color="#7C3AED",
    )
    past_track_id = _seed_id(f"track:{PAST_EVENT_SLUG}:innovation")
    await _insert_if_missing(
        session,
        Track,
        past_track_id,
        id=past_track_id,
        event_id=past_event_id,
        name="Digital Innovation",
        color="#0F766E",
    )

    speaker_ids: dict[str, UUID] = {}
    for key, name, email, bio, company, links in _SPEAKERS:
        speaker_id = _seed_id(f"speaker:{key}")
        speaker_ids[key] = speaker_id
        speaker = await session.get(Speaker, speaker_id)
        if speaker is None:
            session.add(
                Speaker(
                    id=speaker_id,
                    name=name,
                    email=email,
                    bio=bio,
                    company=company,
                    links=links,
                )
            )
        elif speaker.email is None:
            speaker.email = email

    published_agenda_ids: dict[str, UUID] = {}
    for order, (key, title, item_type, start_hour, start_minute, end_hour, end_minute) in enumerate(
        _AGENDA
    ):
        agenda_item_id = _seed_id(f"agenda-item:{key}")
        published_agenda_ids[key] = agenda_item_id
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
            start_at=_event_local_time(2027, 5, 20, start_hour, start_minute),
            end_at=_event_local_time(2027, 5, 20, end_hour, end_minute),
            timezone=EVENT_TIMEZONE_NAME,
        )

        session_spec = _SESSIONS.get(key)
        if session_spec is None:
            continue
        description, session_format, track_key, room_key, speakers = session_spec
        session_row = await session.get(Session, agenda_item_id)
        if session_row is None:
            session.add(
                Session(
                    agenda_item_id=agenda_item_id,
                    description=description,
                    speech_text=_SPEECH_TEXT.get(key),
                    format=session_format,
                    status=SessionStatus.SCHEDULED,
                    language=Language.EN,
                    room_id=room_ids[room_key],
                    track_id=track_ids[track_key],
                )
            )
        elif session_row.speech_text is None and _SPEECH_TEXT.get(key) is not None:
            session_row.speech_text = _SPEECH_TEXT[key]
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

    live_agenda_ids = await _seed_agenda(
        session,
        event_key=LIVE_EVENT_SLUG,
        event_id=live_event_id,
        start_at=live_start_at,
        specs=_LIVE_AGENDA,
        track_ids={"ai": live_track_id},
        room_ids=room_ids,
        speaker_ids=speaker_ids,
        refresh_time_slots=True,
    )
    past_agenda_ids = await _seed_agenda(
        session,
        event_key=PAST_EVENT_SLUG,
        event_id=past_event_id,
        start_at=past_start_at,
        specs=_PAST_AGENDA,
        track_ids={"innovation": past_track_id},
        room_ids=room_ids,
        speaker_ids=speaker_ids,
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
        task_row = await session.get(Task, task_id)
        task_agenda_item_id = (
            published_agenda_ids[task.agenda_item_key] if task.agenda_item_key is not None else None
        )
        if task_row is None:
            session.add(
                Task(
                    id=task_id,
                    event_id=published_event_id,
                    title=task.title,
                    description=task.description,
                    status=task.status,
                    priority=task.priority,
                    due_at=task.due_at,
                    assignee_id=user_ids[task.assignee],
                    created_by_id=admin_id,
                    agenda_item_id=task_agenda_item_id,
                    created_at=SEED_AT,
                    completed_at=task.completed_at,
                )
            )
        elif task_row.agenda_item_id is None:
            task_row.agenda_item_id = task_agenda_item_id

    live_task_specs = (
        (
            "check-in-table",
            "Prepare attendee check-in",
            "Set up the QR scanner, test a sample pass, and keep the manual lookup ready.",
            TaskStatus.TODO,
            TaskPriority.HIGH,
            "staff",
            "doors",
            timedelta(minutes=30),
        ),
        (
            "speaker-demo",
            "Check the live AI demo",
            "Confirm the demo laptop, microphone, and fallback slides with the speaker.",
            TaskStatus.IN_PROGRESS,
            TaskPriority.NORMAL,
            "volunteer",
            "trustworthy-ai",
            timedelta(minutes=45),
        ),
    )
    for key, title, description, status, priority, assignee, agenda_key, due_in in live_task_specs:
        task_id = _seed_id(f"task:{LIVE_EVENT_SLUG}:{key}")
        await _insert_if_missing(
            session,
            Task,
            task_id,
            id=task_id,
            event_id=live_event_id,
            title=title,
            description=description,
            status=status,
            priority=priority,
            due_at=now + due_in,
            assignee_id=user_ids[assignee],
            created_by_id=admin_id,
            agenda_item_id=live_agenda_ids[agenda_key],
            created_at=SEED_AT,
        )

    registrations = (
        (PUBLISHED_EVENT_SLUG, published_event_id, "attendee", RegistrationStatus.CONFIRMED, None),
        (PUBLISHED_EVENT_SLUG, published_event_id, "attendee2", RegistrationStatus.CONFIRMED, None),
        (LIVE_EVENT_SLUG, live_event_id, "attendee", RegistrationStatus.CONFIRMED, None),
        (
            LIVE_EVENT_SLUG,
            live_event_id,
            "attendee2",
            RegistrationStatus.ATTENDED,
            now - timedelta(minutes=10),
        ),
        (
            PAST_EVENT_SLUG,
            past_event_id,
            "attendee",
            RegistrationStatus.ATTENDED,
            past_start_at + timedelta(minutes=15),
        ),
        (
            PAST_EVENT_SLUG,
            past_event_id,
            "attendee2",
            RegistrationStatus.ATTENDED,
            past_start_at + timedelta(minutes=20),
        ),
    )
    for event_key, event_id, user_key, registration_status, checked_in_at in registrations:
        registration_id = _seed_id(f"registration:{event_key}:{user_key}")
        await _insert_if_missing(
            session,
            EventRegistration,
            registration_id,
            id=registration_id,
            event_id=event_id,
            user_id=user_ids[user_key],
            status=registration_status,
            created_at=SEED_AT,
            checked_in_at=checked_in_at,
        )

    event_staff_id = _seed_id(f"event-staff:{LIVE_EVENT_SLUG}:volunteer")
    await _insert_if_missing(
        session,
        EventStaff,
        event_staff_id,
        id=event_staff_id,
        event_id=live_event_id,
        user_id=user_ids["volunteer"],
        role=EventRole.VOLUNTEER,
        role_label="Floor volunteer",
        checked_in_at=None,
        from_organizer_membership=False,
        since=SEED_AT,
    )

    selections = (
        ("attendee", published_agenda_ids["ai-at-scale"]),
        ("attendee", live_agenda_ids["build-with-api"]),
        ("attendee2", live_agenda_ids["trustworthy-ai"]),
        ("attendee2", live_agenda_ids["build-with-api"]),
    )
    for user_key, agenda_item_id in selections:
        selection_id = _seed_id(f"agenda-selection:{user_key}:{agenda_item_id}")
        await _insert_if_missing(
            session,
            AgendaSelection,
            selection_id,
            id=selection_id,
            user_id=user_ids[user_key],
            agenda_item_id=agenda_item_id,
            created_at=SEED_AT,
        )

    for user_key, overall_rating, organizer_rating, venue_rating, comment in (
        (
            "attendee",
            5,
            5,
            "GOOD",
            "Clear schedule, welcoming volunteers, and useful practical sessions.",
        ),
        (
            "attendee2",
            4,
            5,
            "OK",
            "Great speakers; the workshop room could use clearer signage.",
        ),
    ):
        feedback_id = _seed_id(f"event-feedback:{PAST_EVENT_SLUG}:{user_key}")
        await _insert_if_missing(
            session,
            EventFeedback,
            feedback_id,
            id=feedback_id,
            event_id=past_event_id,
            user_id=user_ids[user_key],
            overall_rating=overall_rating,
            organizer_rating=organizer_rating,
            venue_rating=venue_rating,
            session_ratings={
                str(past_agenda_ids["innovation-keynote"]): 5,
                str(past_agenda_ids["future-panel"]): 4,
            },
            comment=comment,
            submitted_at=past_start_at + timedelta(hours=5),
        )

    expectation_id = _seed_id(f"event-expectation:{LIVE_EVENT_SLUG}:attendee")
    await _insert_if_missing(
        session,
        EventExpectation,
        expectation_id,
        id=expectation_id,
        event_id=live_event_id,
        user_id=user_ids["attendee"],
        expectation="Learn how to build a safe AI workflow and meet potential collaborators.",
        created_at=SEED_AT,
        updated_at=SEED_AT,
    )

    for key, user_key, question, answer, legacy_question in (
        (
            "answered",
            "attendee",
            "The microphone at the rear of the room is cutting out during talks.",
            "Thanks for reporting this. We will replace the microphone before the next session.",
            "Will the session slides be available after the event?",
        ),
        (
            "open",
            "attendee2",
            "The accessibility sign is missing near the workshop room entrance.",
            None,
            "Is there a quiet space available during the workshop?",
        ),
    ):
        question_id = _seed_id(f"event-question:{PAST_EVENT_SLUG}:{key}")
        await _insert_if_missing(
            session,
            EventQuestion,
            question_id,
            id=question_id,
            event_id=past_event_id,
            user_id=user_ids[user_key],
            question=question,
            answer=answer,
            created_at=SEED_AT,
            answered_at=SEED_AT if answer is not None else None,
        )
        seeded_question = await session.get(EventQuestion, question_id)
        if seeded_question is not None and seeded_question.question == legacy_question:
            seeded_question.question = question

    update_id = _seed_id(f"event-update:{LIVE_EVENT_SLUG}:doors")
    await _insert_if_missing(
        session,
        EventUpdate,
        update_id,
        id=update_id,
        event_id=live_event_id,
        sender_id=admin_id,
        audience=EventUpdateAudience.ALL_REGISTERED,
        channel=EventUpdateChannel.ANNOUNCEMENT,
        title="Doors are open",
        body="Check in at the welcome desk. The first session begins in 45 minutes.",
        created_at=now - timedelta(minutes=15),
    )

    for user_key in ("attendee", "attendee2"):
        preference_id = _seed_id(f"event-update-preference:{LIVE_EVENT_SLUG}:{user_key}")
        await _insert_if_missing(
            session,
            EventUpdatePreference,
            preference_id,
            id=preference_id,
            event_id=live_event_id,
            user_id=user_ids[user_key],
            schedule_changes=True,
            reminders=True,
            announcements=True,
            partners_offers=False,
            updated_at=SEED_AT,
        )

    demo_event_ids = (
        published_event_id,
        draft_event_id,
        live_event_id,
        past_event_id,
    )
    demo_events = await session.scalars(select(Event).where(Event.id.in_(demo_event_ids)))
    for event in demo_events:
        if event.timezone == _LEGACY_EVENT_TIMEZONE_NAME:
            event.timezone = EVENT_TIMEZONE_NAME

    demo_time_slots = await session.scalars(
        select(TimeSlot)
        .join(AgendaItem, AgendaItem.id == TimeSlot.agenda_item_id)
        .where(AgendaItem.event_id.in_(demo_event_ids))
    )
    for time_slot in demo_time_slots:
        if time_slot.timezone == _LEGACY_EVENT_TIMEZONE_NAME:
            time_slot.timezone = EVENT_TIMEZONE_NAME


async def _run() -> None:
    if get_settings().app_env != "local":
        raise RuntimeError("Demo data may only be seeded when APP_ENV=local.")
    try:
        async with get_sessionmaker()() as session:
            async with session.begin():
                await seed(session, now=datetime.now(UTC))
    finally:
        await get_engine().dispose()
        get_engine.cache_clear()
        get_sessionmaker.cache_clear()


def main() -> None:
    asyncio.run(_run())
    print(
        "Demo data ready.\n"
        "  users: admin@example.com, lead@example.com, staff@example.com, "
        "attendee@example.com, attendee2@example.com, "
        "volunteer@example.com\n"
        f"  password: {DEMO_PASSWORD}\n"
        f"  events: {PUBLISHED_EVENT_SLUG} (published), {LIVE_EVENT_SLUG} (live), "
        f"{PAST_EVENT_SLUG} (past), {DRAFT_EVENT_SLUG} (draft)"
    )


if __name__ == "__main__":
    main()
