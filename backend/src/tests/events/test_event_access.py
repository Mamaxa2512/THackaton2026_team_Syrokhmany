"""The combined organizer-or-staff event access check."""

from uuid import uuid4

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import Forbidden, NotFound
from app.events.service import EventService
from app.organizers.enums import EventRole, MembershipStatus, OrganizerRole
from app.users.models import User, UserStatus
from app.users.schemas import UserRead
from app.users.service import UserService
from tests.factories import (
    create_event,
    create_event_staff,
    create_membership,
    create_organizer,
    create_user,
)


async def actor(session: AsyncSession, user: User) -> UserRead:
    reader = await UserService(session).get_for_session(user.id)
    assert reader is not None
    return reader


@pytest.mark.parametrize("role", list(OrganizerRole))
async def test_organizer_team_member_has_access(
    db_session: AsyncSession,
    role: OrganizerRole,
) -> None:
    organizer = await create_organizer(db_session)
    user = await create_user(db_session, email=f"{uuid4().hex[:8]}@example.com")
    event = await create_event(db_session, organizer=organizer)
    await create_membership(db_session, organizer, user, role=role)

    summary = await EventService(db_session).require_event_access(
        event.id,
        await actor(db_session, user),
    )

    assert summary.id == event.id
    assert summary.organizer.id == organizer.id


@pytest.mark.parametrize("role", [EventRole.LEAD, EventRole.STAFF])
async def test_event_staff_has_access(
    db_session: AsyncSession,
    role: EventRole,
) -> None:
    user = await create_user(db_session, email=f"{uuid4().hex[:8]}@example.com")
    event = await create_event(db_session)
    await create_event_staff(db_session, event, user, role=role)

    summary = await EventService(db_session).require_event_access(
        event.id,
        await actor(db_session, user),
    )

    assert summary.id == event.id


@pytest.mark.parametrize("role", [EventRole.VOLUNTEER, EventRole.SPEAKER])
async def test_other_event_staff_roles_are_denied(
    db_session: AsyncSession,
    role: EventRole,
) -> None:
    user = await create_user(db_session, email=f"{uuid4().hex[:8]}@example.com")
    event = await create_event(db_session)
    await create_event_staff(db_session, event, user, role=role)

    with pytest.raises(Forbidden) as exc_info:
        await EventService(db_session).require_event_access(
            event.id,
            await actor(db_session, user),
        )

    assert exc_info.value.code == "event_access_denied"


async def test_removed_membership_is_denied(db_session: AsyncSession) -> None:
    organizer = await create_organizer(db_session)
    user = await create_user(db_session, email=f"{uuid4().hex[:8]}@example.com")
    event = await create_event(db_session, organizer=organizer)
    await create_membership(
        db_session,
        organizer,
        user,
        status=MembershipStatus.REMOVED,
    )

    with pytest.raises(Forbidden) as exc_info:
        await EventService(db_session).require_event_access(
            event.id,
            await actor(db_session, user),
        )

    assert exc_info.value.code == "event_access_denied"


async def test_unrelated_user_is_denied(db_session: AsyncSession) -> None:
    user = await create_user(db_session, email=f"{uuid4().hex[:8]}@example.com")
    event = await create_event(db_session)

    with pytest.raises(Forbidden) as exc_info:
        await EventService(db_session).require_event_access(
            event.id,
            await actor(db_session, user),
        )

    assert exc_info.value.code == "event_access_denied"
    assert exc_info.value.message == "Insufficient event permissions"


async def test_staff_of_another_event_is_denied(db_session: AsyncSession) -> None:
    user = await create_user(db_session, email=f"{uuid4().hex[:8]}@example.com")
    event = await create_event(db_session)
    other_event = await create_event(db_session)
    await create_event_staff(db_session, other_event, user, role=EventRole.LEAD)

    with pytest.raises(Forbidden):
        await EventService(db_session).require_event_access(
            event.id,
            await actor(db_session, user),
        )


async def test_inactive_user_is_denied(db_session: AsyncSession) -> None:
    organizer = await create_organizer(db_session)
    user = await create_user(
        db_session,
        email=f"{uuid4().hex[:8]}@example.com",
        status=UserStatus.PENDING,
    )
    event = await create_event(db_session, organizer=organizer)
    await create_membership(db_session, organizer, user, role=OrganizerRole.OWNER)

    with pytest.raises(Forbidden) as exc_info:
        await EventService(db_session).require_event_access(
            event.id,
            UserRead.model_validate(user),
        )

    assert exc_info.value.code == "event_access_denied"


async def test_missing_event_raises_not_found(db_session: AsyncSession) -> None:
    user = await create_user(db_session, email=f"{uuid4().hex[:8]}@example.com")

    with pytest.raises(NotFound) as exc_info:
        await EventService(db_session).require_event_access(
            uuid4(),
            await actor(db_session, user),
        )

    assert exc_info.value.code == "event_not_found"


@pytest.mark.parametrize(
    "role",
    [OrganizerRole.OWNER, OrganizerRole.ADMIN, OrganizerRole.MANAGER],
)
async def test_lead_access_accepts_managing_organizer_roles(
    db_session: AsyncSession,
    role: OrganizerRole,
) -> None:
    organizer = await create_organizer(db_session)
    user = await create_user(db_session, email=f"{uuid4().hex[:8]}@example.com")
    event = await create_event(db_session, organizer=organizer)
    await create_membership(db_session, organizer, user, role=role)

    summary = await EventService(db_session).require_event_access(
        event.id,
        await actor(db_session, user),
        lead=True,
    )

    assert summary.id == event.id


async def test_lead_access_rejects_organizer_member(db_session: AsyncSession) -> None:
    organizer = await create_organizer(db_session)
    user = await create_user(db_session, email=f"{uuid4().hex[:8]}@example.com")
    event = await create_event(db_session, organizer=organizer)
    await create_membership(db_session, organizer, user, role=OrganizerRole.MEMBER)

    with pytest.raises(Forbidden) as exc_info:
        await EventService(db_session).require_event_access(
            event.id,
            await actor(db_session, user),
            lead=True,
        )

    assert exc_info.value.code == "event_access_denied"


async def test_lead_access_accepts_lead_staff(db_session: AsyncSession) -> None:
    user = await create_user(db_session, email=f"{uuid4().hex[:8]}@example.com")
    event = await create_event(db_session)
    await create_event_staff(db_session, event, user, role=EventRole.LEAD)

    summary = await EventService(db_session).require_event_access(
        event.id,
        await actor(db_session, user),
        lead=True,
    )

    assert summary.id == event.id


async def test_lead_access_rejects_staff(db_session: AsyncSession) -> None:
    user = await create_user(db_session, email=f"{uuid4().hex[:8]}@example.com")
    event = await create_event(db_session)
    await create_event_staff(db_session, event, user, role=EventRole.STAFF)

    with pytest.raises(Forbidden) as exc_info:
        await EventService(db_session).require_event_access(
            event.id,
            await actor(db_session, user),
            lead=True,
        )

    assert exc_info.value.code == "event_access_denied"
