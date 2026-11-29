from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.participation.models import EventExpectation, EventQuestion
from tests.factories import (
    create_event,
    create_membership,
    create_organizer,
    create_registration,
    create_user,
)
from tests.support import FrozenClock
from tests.utils import assert_response, sign_in


@pytest.fixture
def clock() -> FrozenClock:
    return FrozenClock(datetime(2026, 11, 29, 12, tzinfo=UTC))


async def test_registered_attendee_can_ask_private_question_and_organizer_can_answer(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    attendee = await create_user(db_session, email="attendee@example.com", name="Ada")
    owner = await create_user(db_session, email="owner@example.com", name="Lea")
    event = await create_event(db_session, created_by=owner)
    await create_registration(db_session, event, attendee)

    await sign_in(client, db_session, attendee, now=clock.now())
    submitted = await client.post(
        f"/api/v1/events/{event.id}/questions",
        json={"question": "  Where is the accessible entrance?  "},
    )

    assert_response(submitted, 201)
    question = submitted.json()
    assert question["question"] == "Where is the accessible entrance?"
    assert question["answer"] is None
    assert question["createdAt"] == clock.now().isoformat().replace("+00:00", "Z")

    own_questions = await client.get(f"/api/v1/events/{event.id}/questions/me")
    assert_response(own_questions, 200)
    assert own_questions.json()["total"] == 1
    assert own_questions.json()["items"][0]["id"] == question["id"]

    unauthorized_manager_list = await client.get(f"/api/v1/events/{event.id}/questions")
    assert_response(unauthorized_manager_list, 403)

    await sign_in(client, db_session, owner, token="owner-token", now=clock.now())
    manager_list = await client.get(f"/api/v1/events/{event.id}/questions")
    assert_response(manager_list, 200)
    assert manager_list.json()["items"][0]["userName"] == "Ada"

    answered = await client.patch(
        f"/api/v1/events/{event.id}/questions/{question['id']}",
        json={"answer": "Use the west entrance; it has step-free access."},
    )

    assert_response(answered, 200)
    assert answered.json()["answeredAt"] == clock.now().isoformat().replace("+00:00", "Z")

    await sign_in(client, db_session, attendee, token="attendee-token", now=clock.now())
    own_questions = await client.get(f"/api/v1/events/{event.id}/questions/me")
    assert own_questions.json()["items"][0]["answer"] == (
        "Use the west entrance; it has step-free access."
    )

    records = list(
        await db_session.scalars(select(EventQuestion).where(EventQuestion.event_id == event.id))
    )
    assert len(records) == 1


async def test_questions_require_active_registration_and_nonblank_content(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    user = await create_user(db_session, email="guest@example.com")
    event = await create_event(db_session)
    await sign_in(client, db_session, user, now=clock.now())

    unregistered = await client.post(
        f"/api/v1/events/{event.id}/questions",
        json={"question": "Can I attend remotely?"},
    )
    assert_response(unregistered, 403)
    assert unregistered.json()["error"]["code"] == "registration_required"

    await create_registration(db_session, event, user)
    blank = await client.post(
        f"/api/v1/events/{event.id}/questions",
        json={"question": "   "},
    )
    assert_response(blank, 422)


async def test_event_questions_are_scoped_to_the_event(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    attendee = await create_user(db_session, email="attendee@example.com")
    owner = await create_user(db_session, email="owner@example.com")
    organizer = await create_organizer(db_session)
    await create_membership(db_session, organizer, owner)
    event = await create_event(db_session, organizer=organizer, created_by=owner)
    another_event = await create_event(db_session, organizer=organizer, created_by=owner)
    await create_registration(db_session, event, attendee)
    await sign_in(client, db_session, attendee, now=clock.now())

    question = await client.post(
        f"/api/v1/events/{event.id}/questions",
        json={"question": "What time does registration open?"},
    )
    assert_response(question, 201)

    await sign_in(client, db_session, owner, token="owner-token", now=clock.now())
    wrong_event = await client.patch(
        f"/api/v1/events/{another_event.id}/questions/{question.json()['id']}",
        json={"answer": "It opens at 9."},
    )
    assert_response(wrong_event, 404)


async def test_attendee_can_create_and_update_only_their_own_expectation(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    attendee = await create_user(db_session, email="attendee@example.com")
    owner = await create_user(db_session, email="owner@example.com")
    event = await create_event(db_session, created_by=owner)
    await sign_in(client, db_session, attendee, now=clock.now())

    missing = await client.get(f"/api/v1/events/{event.id}/expectations/me")
    assert_response(missing, 404)

    created = await client.put(
        f"/api/v1/events/{event.id}/expectations/me",
        json={"expectation": "  Learn more about accessible product design.  "},
    )
    assert_response(created, 201)
    assert created.json()["expectation"] == "Learn more about accessible product design."
    expectation_id = created.json()["id"]

    clock.advance(minutes=5)
    updated = await client.put(
        f"/api/v1/events/{event.id}/expectations/me",
        json={"expectation": "Meet product designers and learn about accessibility."},
    )
    assert_response(updated, 200)
    assert updated.json()["id"] == expectation_id
    assert updated.json()["updatedAt"] == clock.now().isoformat().replace("+00:00", "Z")

    records = list(
        await db_session.scalars(
            select(EventExpectation).where(EventExpectation.event_id == event.id)
        )
    )
    assert len(records) == 1

    other_user = await create_user(db_session, email="other@example.com")
    await sign_in(client, db_session, other_user, token="other-token", now=clock.now())
    private = await client.get(f"/api/v1/events/{event.id}/expectations/me")
    assert_response(private, 404)


async def test_expectations_reject_blank_text_and_unpublished_events(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    from app.events.enums import EventStatus

    user = await create_user(db_session, email="user@example.com")
    event = await create_event(
        db_session,
        status=EventStatus.DRAFT,
        start_at=clock.now(),
        end_at=clock.now() + timedelta(hours=1),
    )
    await sign_in(client, db_session, user, now=clock.now())

    unpublished = await client.put(
        f"/api/v1/events/{event.id}/expectations/me",
        json={"expectation": "Learn something new"},
    )
    assert_response(unpublished, 404)

    blank = await client.put(
        f"/api/v1/events/{event.id}/expectations/me",
        json={"expectation": "   "},
    )
    assert_response(blank, 422)
