from datetime import UTC, datetime, timedelta

from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.events.enums import EventStatus, EventType, EventVisibility
from tests.factories import EVENT_START, create_event
from tests.utils import assert_response


async def test_catalog_shows_only_published_public_events(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    public = await create_event(db_session, slug="public-event")
    await create_event(db_session, slug="unlisted-event", visibility=EventVisibility.UNLISTED)
    await create_event(db_session, slug="draft-event", status=EventStatus.DRAFT)
    await create_event(db_session, slug="private-event", visibility=EventVisibility.PRIVATE)
    await create_event(db_session, slug="cancelled-event", status=EventStatus.CANCELLED)

    response = await client.get("/api/v1/events")

    assert_response(response, 200)
    body = response.json()
    assert [item["slug"] for item in body["items"]] == [public.slug]
    assert body["items"][0]["organizer"]["id"] == str(public.organizer_id)
    assert body["total"] == 1
    assert body["limit"] == 20
    assert body["offset"] == 0


async def test_catalog_filters_by_type(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    await create_event(db_session, slug="conference", type=EventType.CONFERENCE)
    hackathon = await create_event(db_session, slug="hackathon", type=EventType.HACKATHON)

    response = await client.get("/api/v1/events", params={"type": "HACKATHON"})

    assert_response(response, 200)
    assert [item["slug"] for item in response.json()["items"]] == [hackathon.slug]


async def test_catalog_filters_by_local_event_date(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    morning = await create_event(
        db_session,
        slug="morning",
        start_at=EVENT_START,
        end_at=EVENT_START + timedelta(hours=2),
        timezone="Europe/Berlin",
    )
    after_midnight = await create_event(
        db_session,
        slug="after-midnight",
        start_at=datetime(2026, 5, 1, 22, 30, tzinfo=UTC),
        end_at=datetime(2026, 5, 2, 0, 30, tzinfo=UTC),
        timezone="Europe/Berlin",
    )

    may_first = await client.get("/api/v1/events", params={"date": "2026-05-01"})
    may_second = await client.get("/api/v1/events", params={"date": "2026-05-02"})

    assert_response(may_first, 200)
    assert_response(may_second, 200)
    assert [item["slug"] for item in may_first.json()["items"]] == [morning.slug]
    assert [item["slug"] for item in may_second.json()["items"]] == [after_midnight.slug]


async def test_catalog_pagination_is_stable(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    for index in range(5):
        await create_event(db_session, slug=f"event-{index}", start_at=EVENT_START)

    full = await client.get("/api/v1/events", params={"limit": 100})
    assert_response(full, 200)
    expected = [item["slug"] for item in full.json()["items"]]

    paged: list[str] = []
    for offset in (0, 2, 4):
        response = await client.get(
            "/api/v1/events",
            params={"limit": 2, "offset": offset},
        )
        assert_response(response, 200)
        paged.extend(item["slug"] for item in response.json()["items"])

    assert paged == expected


async def test_catalog_pagination_is_bounded(
    client: AsyncClient,
) -> None:
    too_large = await client.get("/api/v1/events", params={"limit": 101})
    zero = await client.get("/api/v1/events", params={"limit": 0})
    negative_offset = await client.get("/api/v1/events", params={"offset": -1})

    assert_response(too_large, 422)
    assert_response(zero, 422)
    assert_response(negative_offset, 422)
