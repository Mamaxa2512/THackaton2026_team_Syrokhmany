from datetime import UTC, datetime, timedelta

from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.events.enums import EventStatus
from app.participation.models import EventFeedback
from tests.factories import create_agenda_item, create_event, create_registration, create_user
from tests.support import FrozenClock
from tests.utils import assert_response, sign_in


async def test_attendee_can_submit_and_update_private_event_and_organizer_ratings(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    attendee = await create_user(db_session, email="attendee@example.com", name="Ada")
    owner = await create_user(db_session, email="owner@example.com", name="Lea")
    event = await create_event(
        db_session,
        created_by=owner,
        status=EventStatus.PUBLISHED,
        start_at=datetime(2025, 12, 31, 9, tzinfo=UTC),
        end_at=datetime(2025, 12, 31, 12, tzinfo=UTC),
    )
    await create_registration(db_session, event, attendee)
    session = await create_agenda_item(db_session, event, title="Opening session")

    before_feedback = await client.get(f"/api/v1/events/{event.id}/feedback/summary")

    assert_response(before_feedback, 200)
    assert before_feedback.json() == {
        "eventId": str(event.id),
        "averageOverallRating": None,
        "overallRatingCount": 0,
        "averageOrganizerRating": None,
        "organizerRatingCount": 0,
    }

    await sign_in(client, db_session, attendee, now=clock.now())
    payload = {
        "overallRating": 4,
        "organizerRating": 5,
        "venueRating": "GOOD",
        "sessionRatings": {str(session.id): 5},
        "comment": "  Great event  ",
    }
    submitted = await client.put(
        f"/api/v1/events/{event.id}/feedback/me",
        json=payload,
    )

    assert_response(submitted, 200)
    assert submitted.json()["comment"] == "Great event"
    assert submitted.json()["sessionRatings"] == {str(session.id): 5}
    own_feedback = await client.get(f"/api/v1/events/{event.id}/feedback/me")
    assert_response(own_feedback, 200)
    assert own_feedback.json()["comment"] == "Great event"

    updated = await client.put(
        f"/api/v1/events/{event.id}/feedback/me",
        json={**payload, "overallRating": 3, "comment": "Updated"},
    )
    assert_response(updated, 200)

    summary = await client.get(f"/api/v1/events/{event.id}/feedback/summary")
    assert_response(summary, 200)
    assert summary.json()["averageOverallRating"] == 3.0
    assert summary.json()["overallRatingCount"] == 1
    assert summary.json()["averageOrganizerRating"] == 5.0

    attendee_feedback = await client.get(f"/api/v1/events/{event.id}/feedback")
    assert_response(attendee_feedback, 403)

    await sign_in(client, db_session, owner, token="owner-token", now=clock.now())
    organizer_feedback = await client.get(f"/api/v1/events/{event.id}/feedback")
    assert_response(organizer_feedback, 200)
    assert organizer_feedback.json()["total"] == 1
    assert organizer_feedback.json()["items"][0]["comment"] == "Updated"
    assert organizer_feedback.json()["items"][0]["name"] == "Ada"

    await sign_in(client, db_session, attendee, token="attendee-token", now=clock.now())
    my_registrations = await client.get("/api/v1/users/me/registrations")
    assert_response(my_registrations, 200)
    assert my_registrations.json()["items"][0]["feedbackSubmitted"] is True

    rows = list(
        await db_session.scalars(select(EventFeedback).where(EventFeedback.event_id == event.id))
    )
    assert len(rows) == 1


async def test_feedback_requires_registration_and_an_ended_published_event(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    user = await create_user(db_session, email="user@example.com")
    event = await create_event(
        db_session,
        status=EventStatus.PUBLISHED,
        start_at=clock.now() - timedelta(hours=2),
        end_at=clock.now() + timedelta(hours=1),
    )
    await sign_in(client, db_session, user, now=clock.now())
    payload = {"overallRating": 5, "organizerRating": 4}

    before_end = await client.put(
        f"/api/v1/events/{event.id}/feedback/me",
        json=payload,
    )

    assert_response(before_end, 409)
    assert before_end.json()["error"]["code"] == "feedback_not_open"

    event.end_at = clock.now() - timedelta(minutes=1)
    await db_session.flush()
    unregistered = await client.put(
        f"/api/v1/events/{event.id}/feedback/me",
        json=payload,
    )

    assert_response(unregistered, 403)
    assert unregistered.json()["error"]["code"] == "registration_required"


async def test_feedback_rejects_ratings_for_another_events_session(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    attendee = await create_user(db_session, email="attendee@example.com")
    event = await create_event(
        db_session,
        start_at=datetime(2025, 12, 31, 9, tzinfo=UTC),
        end_at=datetime(2025, 12, 31, 12, tzinfo=UTC),
    )
    other_event = await create_event(db_session)
    await create_registration(db_session, event, attendee)
    other_session = await create_agenda_item(db_session, other_event)
    await sign_in(client, db_session, attendee, now=clock.now())

    response = await client.put(
        f"/api/v1/events/{event.id}/feedback/me",
        json={
            "overallRating": 5,
            "organizerRating": 5,
            "sessionRatings": {str(other_session.id): 4},
        },
    )

    assert_response(response, 404)
    assert await db_session.scalar(select(EventFeedback.id)) is None
