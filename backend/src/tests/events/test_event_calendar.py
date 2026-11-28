from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from tests.factories import create_event
from tests.utils import assert_response


async def test_event_calendar_endpoint(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    event = await create_event(db_session, slug="calendar-event")

    response = await client.get(f"/api/v1/events/{event.slug}/calendar.ics")

    assert_response(response, 200)
    assert response.headers["content-type"].startswith("text/calendar")
    assert (
        'attachment; filename="event-calendar-event.ics"' in response.headers["content-disposition"]
    )
    assert "BEGIN:VCALENDAR" in response.text
    assert "SUMMARY:Test event" in response.text
    assert "DTSTART:20260501T090000Z" in response.text


async def test_unknown_event_calendar_is_not_found(client: AsyncClient) -> None:
    response = await client.get("/api/v1/events/missing/calendar.ics")

    assert_response(response, 404)
