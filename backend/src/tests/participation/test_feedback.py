"""Post-event feedback: submission, idempotent upsert and listing flag."""

from datetime import datetime, timedelta
from uuid import UUID

from httpx import AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.participation.models import EventFeedback, FeedbackSessionRating
from tests.factories import (
    create_agenda_item,
    create_event,
    create_registration,
    create_user,
)
from tests.support import FrozenClock
from tests.utils import assert_response, sign_in


def _ended_event_times(clock: FrozenClock) -> dict[str, object]:
    return {
        "start_at": clock.now() - timedelta(days=2),
        "end_at": clock.now() - timedelta(days=1),
    }


async def _feedback_counts(db_session: AsyncSession) -> tuple[int, int]:
    feedback_total = await db_session.scalar(select(func.count()).select_from(EventFeedback))
    rating_total = await db_session.scalar(select(func.count()).select_from(FeedbackSessionRating))
    return feedback_total or 0, rating_total or 0


async def test_feedback_before_event_end_conflicts(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    user = await create_user(db_session, email="ada@example.com")
    event = await create_event(
        db_session,
        start_at=clock.now() + timedelta(days=1),
        end_at=clock.now() + timedelta(days=2),
    )
    await create_registration(db_session, event, user)
    await sign_in(client, db_session, user, now=clock.now())

    response = await client.put(
        f"/api/v1/events/{event.id}/feedback/me",
        json={"overallRating": 5},
    )

    assert_response(response, 409)
    assert response.json()["error"]["code"] == "event_not_ended"


async def test_feedback_requires_registration(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    user = await create_user(db_session, email="ada@example.com")
    event = await create_event(db_session, **_ended_event_times(clock))
    await sign_in(client, db_session, user, now=clock.now())

    response = await client.put(
        f"/api/v1/events/{event.id}/feedback/me",
        json={"overallRating": 4},
    )

    assert_response(response, 403)
    assert response.json()["error"]["code"] == "event_registration_required"


async def test_feedback_is_saved_with_session_ratings(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    user = await create_user(db_session, email="ada@example.com")
    event = await create_event(db_session, **_ended_event_times(clock))
    keynote = await create_agenda_item(db_session, event, title="Keynote")
    workshop = await create_agenda_item(db_session, event, title="Workshop")
    await create_registration(db_session, event, user)
    await sign_in(client, db_session, user, now=clock.now())

    response = await client.put(
        f"/api/v1/events/{event.id}/feedback/me",
        json={
            "overallRating": 5,
            "venueRating": 4,
            "sessionRatings": [
                {"agendaItemId": str(keynote.id), "rating": 5},
                {"agendaItemId": str(workshop.id), "rating": 3},
            ],
            "comment": "Great workshops and smooth QR check-in!",
        },
    )

    assert_response(response, 200)
    body = response.json()
    assert body["eventId"] == str(event.id)
    assert body["userId"] == str(user.id)
    assert body["overallRating"] == 5
    assert body["venueRating"] == 4
    assert body["comment"] == "Great workshops and smooth QR check-in!"
    assert datetime.fromisoformat(body["submittedAt"]) == clock.now()
    ratings = {UUID(item["agendaItemId"]): item["rating"] for item in body["sessionRatings"]}
    assert ratings == {keynote.id: 5, workshop.id: 3}
    assert await _feedback_counts(db_session) == (1, 2)


async def test_feedback_without_venue_rating_or_comment(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    user = await create_user(db_session, email="ada@example.com")
    event = await create_event(db_session, **_ended_event_times(clock))
    await create_registration(db_session, event, user)
    await sign_in(client, db_session, user, now=clock.now())

    response = await client.put(
        f"/api/v1/events/{event.id}/feedback/me",
        json={"overallRating": 4},
    )

    assert_response(response, 200)
    body = response.json()
    assert body["venueRating"] is None
    assert body["comment"] == ""
    assert body["sessionRatings"] == []


async def test_feedback_resubmission_replaces_one_row_and_rating_set(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    user = await create_user(db_session, email="ada@example.com")
    event = await create_event(db_session, **_ended_event_times(clock))
    keynote = await create_agenda_item(db_session, event, title="Keynote")
    workshop = await create_agenda_item(db_session, event, title="Workshop")
    await create_registration(db_session, event, user)
    await sign_in(client, db_session, user, now=clock.now())
    url = f"/api/v1/events/{event.id}/feedback/me"

    first = await client.put(
        url,
        json={
            "overallRating": 3,
            "sessionRatings": [
                {"agendaItemId": str(keynote.id), "rating": 3},
                {"agendaItemId": str(workshop.id), "rating": 2},
            ],
            "comment": "Okay",
        },
    )
    clock.advance(hours=1)
    second = await client.put(
        url,
        json={
            "overallRating": 5,
            "sessionRatings": [{"agendaItemId": str(keynote.id), "rating": 5}],
            "comment": "Actually great",
        },
    )

    assert_response(first, 200)
    assert_response(second, 200)
    assert second.json()["id"] == first.json()["id"]
    assert second.json()["overallRating"] == 5
    assert second.json()["comment"] == "Actually great"
    assert datetime.fromisoformat(second.json()["submittedAt"]) == clock.now()
    assert second.json()["sessionRatings"] == [{"agendaItemId": str(keynote.id), "rating": 5}]
    assert await _feedback_counts(db_session) == (1, 1)


async def test_feedback_with_foreign_agenda_item_is_not_found(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    user = await create_user(db_session, email="ada@example.com")
    event = await create_event(db_session, **_ended_event_times(clock))
    other_event = await create_event(db_session, **_ended_event_times(clock))
    foreign_item = await create_agenda_item(db_session, other_event, title="Foreign")
    await create_registration(db_session, event, user)
    await sign_in(client, db_session, user, now=clock.now())

    response = await client.put(
        f"/api/v1/events/{event.id}/feedback/me",
        json={
            "overallRating": 5,
            "sessionRatings": [{"agendaItemId": str(foreign_item.id), "rating": 4}],
        },
    )

    assert_response(response, 404)
    assert response.json()["error"]["code"] == "agenda_item_not_found"
    assert await _feedback_counts(db_session) == (0, 0)


async def test_feedback_submitted_flag_flips_on_my_registrations(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    user = await create_user(db_session, email="ada@example.com")
    event = await create_event(db_session, **_ended_event_times(clock))
    await create_registration(db_session, event, user)
    await sign_in(client, db_session, user, now=clock.now())

    before = await client.get("/api/v1/users/me/registrations")
    assert_response(before, 200)
    assert before.json()["items"][0]["feedbackSubmitted"] is False

    submitted = await client.put(
        f"/api/v1/events/{event.id}/feedback/me",
        json={"overallRating": 5},
    )
    assert_response(submitted, 200)

    after = await client.get("/api/v1/users/me/registrations")
    assert_response(after, 200)
    assert after.json()["items"][0]["feedbackSubmitted"] is True


async def test_my_registrations_flags_only_feedback_for_that_event(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    user = await create_user(db_session, email="ada@example.com")
    ended = await create_event(db_session, title="Ended", **_ended_event_times(clock))
    upcoming = await create_event(db_session, title="Upcoming")
    await create_registration(db_session, ended, user)
    await create_registration(db_session, upcoming, user)
    await sign_in(client, db_session, user, now=clock.now())
    await client.put(f"/api/v1/events/{ended.id}/feedback/me", json={"overallRating": 5})

    response = await client.get("/api/v1/users/me/registrations")

    assert_response(response, 200)
    flags = {item["eventId"]: item["feedbackSubmitted"] for item in response.json()["items"]}
    assert flags == {str(ended.id): True, str(upcoming.id): False}


async def test_feedback_rejects_out_of_range_ratings(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    user = await create_user(db_session, email="ada@example.com")
    event = await create_event(db_session, **_ended_event_times(clock))
    await create_registration(db_session, event, user)
    await sign_in(client, db_session, user, now=clock.now())

    response = await client.put(
        f"/api/v1/events/{event.id}/feedback/me",
        json={"overallRating": 6},
    )

    assert_response(response, 422)


async def test_feedback_requires_authentication(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    event = await create_event(db_session, **_ended_event_times(clock))

    response = await client.put(
        f"/api/v1/events/{event.id}/feedback/me",
        json={"overallRating": 5},
    )

    assert_response(response, 401)
