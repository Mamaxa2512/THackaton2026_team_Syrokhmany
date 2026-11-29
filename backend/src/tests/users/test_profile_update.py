from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.enums import Language
from tests.factories import create_user
from tests.utils import assert_response, sign_in

PROFILE_URL = "/api/v1/users/me"


async def test_partial_update_keeps_other_fields(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    user = await create_user(
        db_session,
        email="attendee@example.com",
        name="Old Name",
        locale=Language.SK,
        timezone="Europe/Berlin",
        notifications_enabled=False,
    )
    await sign_in(client, db_session, user)

    response = await client.patch(PROFILE_URL, json={"name": "New Name"})

    assert_response(response, 200)
    body = response.json()
    assert body["id"] == str(user.id)
    assert body["name"] == "New Name"
    assert body["email"] == "attendee@example.com"
    assert body["locale"] == "SK"
    assert body["timezone"] == "Europe/Berlin"
    assert body["notificationsEnabled"] is False
    await db_session.refresh(user)
    assert user.name == "New Name"


async def test_updates_locale_timezone_and_notifications(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    user = await create_user(db_session, timezone="UTC")
    await sign_in(client, db_session, user)

    response = await client.patch(
        PROFILE_URL,
        json={
            "locale": "RU",
            "timezone": "Europe/Bratislava",
            "notificationsEnabled": False,
        },
    )

    assert_response(response, 200)
    body = response.json()
    assert body["locale"] == "RU"
    assert body["timezone"] == "Europe/Bratislava"
    assert body["notificationsEnabled"] is False
    await db_session.refresh(user)
    assert user.locale == Language.RU
    assert user.timezone == "Europe/Bratislava"
    assert user.notifications_enabled is False


async def test_invalid_timezone_returns_422(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    user = await create_user(db_session, timezone="Europe/Berlin")
    await sign_in(client, db_session, user)

    response = await client.patch(PROFILE_URL, json={"timezone": "Mars/Olympus"})

    assert_response(response, 422)
    assert response.json()["error"]["code"] == "validation_error"
    await db_session.refresh(user)
    assert user.timezone == "Europe/Berlin"


async def test_name_outside_the_length_limits_returns_422(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    user = await create_user(db_session)
    await sign_in(client, db_session, user)

    empty = await client.patch(PROFILE_URL, json={"name": ""})
    too_long = await client.patch(PROFILE_URL, json={"name": "x" * 201})

    assert_response(empty, 422)
    assert_response(too_long, 422)


async def test_explicit_null_for_a_required_field_returns_422(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    user = await create_user(db_session, timezone="Europe/Berlin")
    await sign_in(client, db_session, user)

    response = await client.patch(PROFILE_URL, json={"timezone": None})

    assert_response(response, 422)
    assert response.json()["error"]["code"] == "validation_error"
    await db_session.refresh(user)
    assert user.timezone == "Europe/Berlin"


async def test_name_can_be_cleared_with_null(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    user = await create_user(db_session, name="Old Name")
    await sign_in(client, db_session, user)

    response = await client.patch(PROFILE_URL, json={"name": None})

    assert_response(response, 200)
    assert response.json()["name"] is None
    await db_session.refresh(user)
    assert user.name is None


async def test_unauthenticated_returns_401(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    user = await create_user(db_session, name="Old Name")

    response = await client.patch(PROFILE_URL, json={"name": "New Name"})

    assert_response(response, 401)
    assert response.json()["error"]["code"] == "unauthenticated"
    await db_session.refresh(user)
    assert user.name == "Old Name"


async def test_response_is_camel_case(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    user = await create_user(db_session)
    await sign_in(client, db_session, user)

    response = await client.patch(PROFILE_URL, json={"name": "Attendee"})

    assert_response(response, 200)
    body = response.json()
    assert set(body) == {
        "id",
        "email",
        "name",
        "locale",
        "timezone",
        "globalRole",
        "status",
        "notificationsEnabled",
        "emailVerifiedAt",
    }


async def test_the_updated_user_is_returned_by_the_profile_endpoint(
    client: AsyncClient,
    db_session: AsyncSession,
) -> None:
    user = await create_user(db_session)
    await sign_in(client, db_session, user)

    await client.patch(PROFILE_URL, json={"timezone": "Europe/Berlin"})
    response = await client.get(PROFILE_URL)

    assert_response(response, 200)
    assert response.json()["timezone"] == "Europe/Berlin"
