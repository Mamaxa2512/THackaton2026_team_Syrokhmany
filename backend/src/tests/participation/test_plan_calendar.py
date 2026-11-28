from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from tests.factories import (
    create_agenda_item,
    create_agenda_selection,
    create_event,
    create_user,
)
from tests.utils import assert_response, sign_in


async def test_personal_plan_calendar_requires_authentication(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    event = await create_event(db_session)

    response = await client.get(
        "/api/v1/users/me/agenda-selections/calendar.ics",
        params={"eventId": str(event.id)},
    )

    assert_response(response, 401)


async def test_personal_plan_calendar_contains_only_selected_slots(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    user = await create_user(db_session)
    event = await create_event(db_session, slug="plan-event")
    selected = await create_agenda_item(db_session, event, title="Opening keynote")
    other = await create_agenda_item(db_session, event, title="Not selected", order=1)
    await create_agenda_selection(db_session, user, selected)
    await sign_in(client, db_session, user)

    response = await client.get(
        "/api/v1/users/me/agenda-selections/calendar.ics",
        params={"eventId": str(event.id)},
    )

    assert_response(response, 200)
    assert response.headers["content-type"].startswith("text/calendar")
    assert "SUMMARY:Opening keynote" in response.text
    assert "SUMMARY:Not selected" not in response.text
    assert f"UID:agenda-item-{selected.id}@event-experience" in response.text
    assert f"UID:agenda-item-{other.id}@event-experience" not in response.text
