from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

from sqlalchemy.ext.asyncio import AsyncSession

from app.agenda.enums import AgendaItemType, SessionFormat, SessionStatus, SpeakerRole
from app.agenda.models import AgendaItem, Session, SessionSpeaker, Speaker, TimeSlot, Track
from app.auth.models import AuthSession, AuthToken, AuthTokenPurpose
from app.calendars.enums import CalendarConnectionStatus, CalendarProviderName
from app.calendars.models import CalendarConnection
from app.core.enums import Language
from app.core.security import hash_code, hash_session_token
from app.events.enums import EventStatus, EventType, EventVisibility, PerkCategory
from app.events.models import Event, EventPerk, Room, Venue
from app.notifications.enums import (
    DeliveryChannel,
    NotificationStatus,
    NotificationType,
)
from app.notifications.models import ScheduledNotification
from app.organizers.enums import EventRole, MembershipStatus, OrganizerRole
from app.organizers.models import EventStaff, Organizer, OrganizerMembership
from app.participation.enums import RegistrationStatus
from app.participation.models import AgendaSelection, EventRegistration
from app.tasks.enums import TaskPriority, TaskStatus
from app.tasks.models import Task
from app.users.models import PushSubscription, User, UserStatus

EVENT_START = datetime(2026, 5, 1, 9, 0, tzinfo=UTC)
DEFAULT_SESSION_TOKEN = "test-session-token"


async def create[ModelT](session: AsyncSession, model: type[ModelT], **values: Any) -> ModelT:
    """Insert a model instance and flush it inside the current transaction.

    Domain-specific factories (#81+) wrap this helper with defaults.
    """
    instance = model(**values)
    session.add(instance)
    await session.flush()
    return instance


async def create_venue(session: AsyncSession, **overrides: Any) -> Venue:
    values: dict[str, Any] = {
        "name": "Telekom Hall",
        "address": "Friedrich-Ebert-Allee 140, Bonn",
    }
    values.update(overrides)
    return await create(session, Venue, **values)


async def create_room(session: AsyncSession, venue: Venue, **overrides: Any) -> Room:
    values: dict[str, Any] = {
        "venue_id": venue.id,
        "name": "Room A",
        "floor": "1",
        "capacity": 80,
    }
    values.update(overrides)
    return await create(session, Room, **values)


async def create_organizer(
    session: AsyncSession,
    *,
    name: str = "Telekom Events",
    slug: str | None = None,
    **overrides: Any,
) -> Organizer:
    values: dict[str, Any] = {
        "name": name,
        "slug": slug or f"team-{uuid4().hex[:8]}",
        "created_at": datetime.now(UTC),
    }
    values.update(overrides)
    return await create(session, Organizer, **values)


async def create_membership(
    session: AsyncSession,
    organizer: Organizer,
    user: User,
    *,
    role: OrganizerRole = OrganizerRole.OWNER,
    status: MembershipStatus = MembershipStatus.ACTIVE,
    since: datetime | None = None,
) -> OrganizerMembership:
    return await create(
        session,
        OrganizerMembership,
        organizer_id=organizer.id,
        user_id=user.id,
        role=role,
        status=status,
        since=since or datetime.now(UTC),
    )


async def create_event_staff(
    session: AsyncSession,
    event: Event,
    user: User,
    *,
    role: EventRole = EventRole.STAFF,
    role_label: str | None = None,
    since: datetime | None = None,
    checked_in_at: datetime | None = None,
) -> EventStaff:
    return await create(
        session,
        EventStaff,
        event_id=event.id,
        user_id=user.id,
        role=role,
        role_label=role_label,
        since=since or datetime.now(UTC),
        checked_in_at=checked_in_at,
    )


async def create_event(
    session: AsyncSession,
    *,
    venue: Venue | None = None,
    organizer: Organizer | None = None,
    created_by: User | None = None,
    **overrides: Any,
) -> Event:
    if created_by is None:
        created_by = await create_user(
            session,
            email=f"creator-{uuid4().hex[:8]}@example.com",
        )
    if organizer is None:
        organizer = await create_organizer(session)
        await create_membership(session, organizer, created_by)

    values: dict[str, Any] = {
        "slug": f"event-{uuid4().hex[:8]}",
        "title": "Test event",
        "description": "A test event",
        "type": EventType.CONFERENCE,
        "status": EventStatus.PUBLISHED,
        "visibility": EventVisibility.PUBLIC,
        "start_at": EVENT_START,
        "end_at": EVENT_START + timedelta(hours=8),
        "timezone": "Europe/Berlin",
        "default_language": Language.EN,
        "registration_required": False,
        "organizer_id": organizer.id,
        "created_by_id": created_by.id,
    }
    if venue is not None:
        values["venue_id"] = venue.id
    values.update(overrides)
    return await create(session, Event, **values)


async def create_perk(session: AsyncSession, event: Event, **overrides: Any) -> EventPerk:
    values: dict[str, Any] = {
        "event_id": event.id,
        "category": PerkCategory.MERCH,
        "name": "T-shirt",
        "description": "Event T-shirt",
        "position": 0,
        "is_active": True,
    }
    values.update(overrides)
    return await create(session, EventPerk, **values)


async def create_track(session: AsyncSession, event: Event, **overrides: Any) -> Track:
    values: dict[str, Any] = {
        "event_id": event.id,
        "name": "Main track",
        "color": "#0F766E",
    }
    values.update(overrides)
    return await create(session, Track, **values)


async def create_speaker(session: AsyncSession, **overrides: Any) -> Speaker:
    values: dict[str, Any] = {"name": "Ada Lovelace", "company": "Telekom"}
    values.update(overrides)
    return await create(session, Speaker, **values)


async def create_agenda_item(
    session: AsyncSession,
    event: Event,
    *,
    start_at: datetime = EVENT_START,
    end_at: datetime | None = None,
    **overrides: Any,
) -> AgendaItem:
    values: dict[str, Any] = {
        "event_id": event.id,
        "title": "Opening keynote",
        "type": AgendaItemType.MAIN_PROGRAM,
        "order": 0,
    }
    values.update(overrides)
    item = await create(session, AgendaItem, **values)
    await create(
        session,
        TimeSlot,
        agenda_item_id=item.id,
        start_at=start_at,
        end_at=end_at or start_at + timedelta(hours=1),
        timezone=event.timezone,
    )
    return item


async def create_session(
    session: AsyncSession,
    agenda_item: AgendaItem,
    *,
    room: Room | None = None,
    track: Track | None = None,
    **overrides: Any,
) -> Session:
    values: dict[str, Any] = {
        "agenda_item_id": agenda_item.id,
        "description": "Session description",
        "format": SessionFormat.TALK,
        "status": SessionStatus.SCHEDULED,
        "language": Language.EN,
    }
    if room is not None:
        values["room_id"] = room.id
    if track is not None:
        values["track_id"] = track.id
    values.update(overrides)
    return await create(session, Session, **values)


async def attach_speaker(
    session: AsyncSession,
    session_item: Session,
    speaker: Speaker,
    *,
    role: SpeakerRole = SpeakerRole.SPEAKER,
) -> SessionSpeaker:
    return await create(
        session,
        SessionSpeaker,
        session_id=session_item.agenda_item_id,
        speaker_id=speaker.id,
        role=role,
    )


async def create_user(
    session: AsyncSession,
    *,
    email: str = "attendee@example.com",
    status: UserStatus = UserStatus.ACTIVE,
    **values: Any,
) -> User:
    return await create(
        session,
        User,
        email=email,
        status=status,
        email_verified_at=datetime.now(UTC) if status is UserStatus.ACTIVE else None,
        **values,
    )


async def create_login_token(
    session: AsyncSession,
    user: User,
    *,
    code: str = "12345678",
    secret: str,
    now: datetime | None = None,
    ttl: timedelta = timedelta(minutes=10),
    attempts: int = 0,
) -> AuthToken:
    created_at = now or datetime.now(UTC)
    return await create(
        session,
        AuthToken,
        user_id=user.id,
        purpose=AuthTokenPurpose.LOGIN_CODE,
        token_hash=hash_code(code, secret),
        attempts=attempts,
        expires_at=created_at + ttl,
    )


async def create_auth_session(
    session: AsyncSession,
    user: User,
    *,
    token: str = "test-session-token",
    now: datetime | None = None,
    ttl: timedelta = timedelta(days=30),
    revoked_at: datetime | None = None,
    user_agent: str | None = None,
) -> AuthSession:
    created_at = now or datetime.now(UTC)
    return await create(
        session,
        AuthSession,
        user_id=user.id,
        token_hash=hash_session_token(token),
        expires_at=created_at + ttl,
        revoked_at=revoked_at,
        user_agent=user_agent,
    )


async def create_push_subscription(
    session: AsyncSession,
    user: User,
    *,
    endpoint: str | None = None,
    p256dh: str = "test-p256dh-key",
    auth: str = "test-auth-key",
    user_agent: str | None = "pytest-agent",
    revoked_at: datetime | None = None,
) -> PushSubscription:
    return await create(
        session,
        PushSubscription,
        user_id=user.id,
        endpoint=endpoint or f"https://push.example.com/send/{uuid4().hex}",
        p256dh=p256dh,
        auth=auth,
        user_agent=user_agent,
        revoked_at=revoked_at,
    )


async def create_registration(
    session: AsyncSession,
    event: Event,
    user: User,
    **overrides: Any,
) -> EventRegistration:
    values: dict[str, Any] = {
        "event_id": event.id,
        "user_id": user.id,
        "status": RegistrationStatus.CONFIRMED,
    }
    values.update(overrides)
    return await create(session, EventRegistration, **values)


async def create_agenda_selection(
    session: AsyncSession,
    user: User,
    agenda_item: AgendaItem,
    **overrides: Any,
) -> AgendaSelection:
    values: dict[str, Any] = {
        "user_id": user.id,
        "agenda_item_id": agenda_item.id,
    }
    values.update(overrides)
    return await create(session, AgendaSelection, **values)


async def create_task(
    session: AsyncSession,
    event: Event,
    *,
    created_by: User | None = None,
    assignee: User | None = None,
    agenda_item: AgendaItem | None = None,
    **overrides: Any,
) -> Task:
    if created_by is None:
        created_by = await create_user(
            session,
            email=f"task-creator-{uuid4().hex[:8]}@example.com",
        )
    values: dict[str, Any] = {
        "event_id": event.id,
        "title": "Test task",
        "description": None,
        "status": TaskStatus.TODO,
        "priority": TaskPriority.NORMAL,
        "due_at": None,
        "assignee_id": assignee.id if assignee is not None else None,
        "created_by_id": created_by.id,
        "agenda_item_id": agenda_item.id if agenda_item is not None else None,
        "created_at": datetime(2026, 1, 1, 12, tzinfo=UTC),
    }
    values.update(overrides)
    return await create(session, Task, **values)


async def create_scheduled_notification(
    session: AsyncSession,
    *,
    user: User,
    send_at: datetime,
    **overrides: Any,
) -> ScheduledNotification:
    values: dict[str, Any] = {
        "user_id": user.id,
        "type": NotificationType.PLAN_DIGEST,
        "dedupe_key": f"{user.id}:{uuid4().hex}",
        "params": {"day": send_at.date().isoformat()},
        "send_at": send_at,
        "status": NotificationStatus.SCHEDULED,
        "channel": DeliveryChannel.EMAIL,
    }
    values.update(overrides)
    return await create(session, ScheduledNotification, **values)


async def create_calendar_connection(
    session: AsyncSession,
    user: User,
    *,
    provider: CalendarProviderName = CalendarProviderName.GOOGLE,
    provider_account_id: str = "attendee@example.com",
    **overrides: Any,
) -> CalendarConnection:
    values: dict[str, Any] = {
        "user_id": user.id,
        "provider": provider,
        "provider_account_id": provider_account_id,
        "status": CalendarConnectionStatus.ACTIVE,
        "sync_enabled": True,
        "scopes": [],
    }
    values.update(overrides)
    return await create(session, CalendarConnection, **values)
