from datetime import UTC, date, datetime

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.notifications.digest import DigestService
from tests.factories import create_agenda_item, create_agenda_selection, create_event, create_user
from tests.support import FakeEmailSender
from tests.utils import assert_response, sign_in


async def test_registration_then_day_digest(
    client: AsyncClient,
    db_session: AsyncSession,
    email_sender: FakeEmailSender,
) -> None:
    user = await create_user(db_session, email="ada@example.com", name="Ada")
    event = await create_event(db_session, title="Demo Conference")
    selected = await create_agenda_item(db_session, event, title="Opening keynote")
    await create_agenda_selection(db_session, user, selected)
    await sign_in(client, db_session, user)

    registration = await client.put(f"/api/v1/events/{event.id}/registrations/me")
    assert_response(registration, 201)

    result = await DigestService(db_session).run_digest_job(
        email_sender,
        day=date(2026, 5, 1),
        now=datetime(2026, 5, 1, 8, 0, tzinfo=UTC),
    )

    assert result.sent == 1
    assert len(email_sender.messages) == 2
    confirmation, digest = email_sender.messages
    assert "registered" in confirmation.subject.lower()
    assert selected.title in digest.text
