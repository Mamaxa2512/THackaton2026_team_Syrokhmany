"""Error envelope and status codes across the newly added areas."""

from datetime import timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from tests import factories
from tests.integration.helpers import (
    FROZEN_NOW,
    assert_error,
    create_team_event,
    unique_email,
)
from tests.support import FrozenClock
from tests.utils import sign_in


@pytest.fixture
def clock() -> FrozenClock:
    return FrozenClock(FROZEN_NOW)


async def test_profile_update_error_uses_the_public_envelope(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    user = await factories.create_user(db_session, email=unique_email("profile"))
    await sign_in(client, db_session, user, now=clock.now())

    response = await client.patch("/api/v1/users/me", json={"timezone": "Mars/Olympus"})

    assert_error(response, 422, "validation_error")


async def test_unauthenticated_attendee_list_uses_the_public_envelope(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    team = await create_team_event(db_session)

    response = await client.get(f"/api/v1/events/{team.event.id}/registrations")

    assert_error(response, 401, "unauthenticated")


async def test_unknown_pass_code_is_a_404_envelope(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    team = await create_team_event(db_session)
    await sign_in(client, db_session, team.owner, now=clock.now())

    response = await client.post(
        f"/api/v1/events/{team.event.id}/check-in",
        json={"passCode": "DT-NOT-A-REAL-CODE"},
    )

    assert_error(response, 404, "registration_not_found")


async def test_duplicate_staff_assignment_is_a_409_envelope(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    team = await create_team_event(db_session)
    await sign_in(client, db_session, team.owner, now=clock.now())
    email = unique_email("desk")

    first = await client.post(
        f"/api/v1/events/{team.event.id}/staff",
        json={"email": email, "roleLabel": "Check-in Desk"},
    )
    duplicate = await client.post(
        f"/api/v1/events/{team.event.id}/staff",
        json={"email": email, "roleLabel": "Door"},
    )

    assert first.status_code == 201, first.text
    assert_error(duplicate, 409, "event_staff_exists")


async def test_unrelated_user_creating_a_track_is_a_403_envelope(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    team = await create_team_event(db_session)
    outsider = await factories.create_user(db_session, email=unique_email("outsider"))
    await sign_in(client, db_session, outsider, now=clock.now())

    response = await client.post(
        f"/api/v1/events/{team.event.id}/tracks",
        json={"name": "Unauthorised track"},
    )

    assert_error(response, 403, "organizer_access_denied")


async def test_out_of_range_feedback_rating_is_a_422_envelope(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    team = await create_team_event(
        db_session,
        start_at=clock.now() - timedelta(days=2),
        end_at=clock.now() - timedelta(days=1),
    )
    attendee = await factories.create_user(db_session, email=unique_email("attendee"))
    await factories.create_registration(db_session, team.event, attendee)
    await sign_in(client, db_session, attendee, now=clock.now())

    response = await client.put(
        f"/api/v1/events/{team.event.id}/feedback/me",
        json={"overallRating": 6},
    )

    assert_error(response, 422, "validation_error")
