"""Shared setup and assertions for the cross-domain integration flows.

These helpers only compose the existing factories. They keep the new tests
focused on behaviour that spans several domains rather than on row setup.
"""

from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import uuid4

from httpx import Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.events.enums import EventStatus
from app.events.models import Event
from app.organizers.enums import OrganizerRole
from app.organizers.models import Organizer
from app.users.models import User
from tests import factories

# After the default factory event (May 1st) and after the seed instant, so
# post-event feedback and the seeded views can both be exercised.
FROZEN_NOW = datetime(2026, 6, 1, 12, 0, tzinfo=UTC)


def unique_email(prefix: str) -> str:
    return f"{prefix}-{uuid4().hex[:8]}@example.com"


@dataclass(frozen=True)
class TeamEvent:
    """An event with one owner in its organizer team."""

    owner: User
    organizer: Organizer
    event: Event


async def create_team_event(
    session: AsyncSession,
    *,
    status: EventStatus = EventStatus.PUBLISHED,
    start_at: datetime | None = None,
    end_at: datetime | None = None,
    title: str = "Integration event",
) -> TeamEvent:
    owner = await factories.create_user(
        session,
        email=unique_email("owner"),
        name="Team Owner",
    )
    organizer = await factories.create_organizer(session)
    await factories.create_membership(session, organizer, owner, role=OrganizerRole.OWNER)
    overrides: dict[str, object] = {"title": title}
    if start_at is not None:
        overrides["start_at"] = start_at
    if end_at is not None:
        overrides["end_at"] = end_at
    event = await factories.create_event(
        session,
        organizer=organizer,
        created_by=owner,
        status=status,
        **overrides,
    )
    return TeamEvent(owner=owner, organizer=organizer, event=event)


def assert_error(response: Response, status_code: int, code: str) -> dict[str, str]:
    """Assert the public ``{"error": {"code", "message"}}`` envelope."""
    assert response.status_code == status_code, (
        f"expected HTTP {status_code}, got {response.status_code}: {response.text}"
    )
    body = response.json()
    assert set(body) == {"error"}, body
    error = body["error"]
    assert set(error) == {"code", "message"}, error
    assert error["code"] == code
    assert isinstance(error["message"], str) and error["message"]
    return error


def parse_instant(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))
