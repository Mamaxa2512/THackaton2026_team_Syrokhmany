from httpx import AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from tests.factories import create
from tests.support import HarnessRow
from tests.utils import assert_response


async def test_health_checks_the_test_database(client: AsyncClient) -> None:
    response = await client.get("/health")

    assert_response(response, 200)
    assert response.json() == {"status": "ok", "database": "ok"}


async def test_created_row_is_visible_in_the_same_test(db_session: AsyncSession) -> None:
    await create(db_session, HarnessRow, name="first")
    await db_session.commit()

    count = await db_session.scalar(select(func.count()).select_from(HarnessRow))
    assert count == 1


async def test_rows_from_other_tests_are_rolled_back(db_session: AsyncSession) -> None:
    count = await db_session.scalar(select(func.count()).select_from(HarnessRow))

    assert count == 0
