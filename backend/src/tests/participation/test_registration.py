from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.email import EmailMessage
from app.participation.enums import RegistrationStatus
from app.users.models import UserStatus
from tests.factories import create_event, create_user
from tests.support import FakeEmailSender
from tests.utils import assert_response, sign_in


async def test_registration_sends_confirmation_immediately(
    client: AsyncClient,
    db_session: AsyncSession,
    email_sender: FakeEmailSender,
) -> None:
    user = await create_user(db_session, email="ada@example.com", name="Ada")
    event = await create_event(db_session, title="Demo Conference")
    await sign_in(client, db_session, user)

    response = await client.put(f"/api/v1/events/{event.id}/registrations/me")

    assert_response(response, 201)
    body = response.json()
    assert body["eventId"] == str(event.id)
    assert body["status"] == RegistrationStatus.CONFIRMED.value
    assert response.headers["location"].endswith(f"/events/{event.id}/registrations/me")

    assert len(email_sender.messages) == 1
    message: EmailMessage = email_sender.messages[0]
    assert message.to == user.email
    assert "Demo Conference" in message.subject
    assert len(message.attachments) == 1
    assert message.attachments[0].mime_type == "text/calendar"
    assert b"BEGIN:VCALENDAR" in message.attachments[0].content


async def test_duplicate_registration_is_idempotent_and_does_not_resend(
    client: AsyncClient,
    db_session: AsyncSession,
    email_sender: FakeEmailSender,
) -> None:
    user = await create_user(db_session)
    event = await create_event(db_session)
    await sign_in(client, db_session, user)
    url = f"/api/v1/events/{event.id}/registrations/me"

    first = await client.put(url)
    second = await client.put(url)

    assert_response(first, 201)
    assert_response(second, 200)
    assert first.json()["id"] == second.json()["id"]
    assert len(email_sender.messages) == 1


async def test_cancelled_registration_can_be_recreated(
    client: AsyncClient,
    db_session: AsyncSession,
    email_sender: FakeEmailSender,
) -> None:
    user = await create_user(db_session)
    event = await create_event(db_session)
    await sign_in(client, db_session, user)
    url = f"/api/v1/events/{event.id}/registrations/me"

    assert_response(await client.put(url), 201)
    assert_response(await client.delete(url), 204)
    recreated = await client.put(url)

    assert_response(recreated, 201)
    assert recreated.json()["status"] == RegistrationStatus.CONFIRMED.value
    assert len(email_sender.messages) == 2


async def test_registration_requires_active_user(
    client: AsyncClient,
    db_session: AsyncSession,
    email_sender: FakeEmailSender,
) -> None:
    user = await create_user(db_session, status=UserStatus.PENDING)
    event = await create_event(db_session)
    await sign_in(client, db_session, user)

    response = await client.put(f"/api/v1/events/{event.id}/registrations/me")

    assert_response(response, 403)
    assert email_sender.messages == []


async def test_registration_requires_authentication(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    event = await create_event(db_session)

    response = await client.put(f"/api/v1/events/{event.id}/registrations/me")

    assert_response(response, 401)


async def test_registration_for_unknown_event_is_not_found(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    user = await create_user(db_session)
    await sign_in(client, db_session, user)

    response = await client.put(
        "/api/v1/events/00000000-0000-0000-0000-000000000000/registrations/me"
    )

    assert_response(response, 404)


async def test_cancel_is_idempotent(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    user = await create_user(db_session)
    event = await create_event(db_session)
    await sign_in(client, db_session, user)

    response = await client.delete(f"/api/v1/events/{event.id}/registrations/me")

    assert_response(response, 204)
