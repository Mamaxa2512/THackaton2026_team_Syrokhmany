"""Queries confined to organizer aggregates."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.organizers.enums import MembershipStatus, OrganizerRole
from app.organizers.models import Organizer, OrganizerInvitation, OrganizerMembership


async def add(
    session: AsyncSession, record: Organizer | OrganizerMembership | OrganizerInvitation
) -> None:
    session.add(record)
    await session.flush()


async def get_organizer(
    session: AsyncSession, organizer_id: UUID, *, lock: bool = False
) -> Organizer | None:
    query = select(Organizer).where(Organizer.id == organizer_id)
    if lock:
        query = query.with_for_update()
    return await session.scalar(query.execution_options(populate_existing=True))


async def get_member(
    session: AsyncSession, organizer_id: UUID, user_id: UUID
) -> OrganizerMembership | None:
    return await session.scalar(
        select(OrganizerMembership)
        .where(
            OrganizerMembership.organizer_id == organizer_id,
            OrganizerMembership.user_id == user_id,
        )
        .execution_options(populate_existing=True)
    )


async def owner_count(session: AsyncSession, organizer_id: UUID) -> int:
    return int(
        await session.scalar(
            select(func.count())
            .select_from(OrganizerMembership)
            .where(
                OrganizerMembership.organizer_id == organizer_id,
                OrganizerMembership.role == OrganizerRole.OWNER,
                OrganizerMembership.status == MembershipStatus.ACTIVE,
            )
        )
        or 0
    )


async def list_members(
    session: AsyncSession, organizer_id: UUID, limit: int, offset: int
) -> list[OrganizerMembership]:
    return list(
        await session.scalars(
            select(OrganizerMembership)
            .where(
                OrganizerMembership.organizer_id == organizer_id,
                OrganizerMembership.status != MembershipStatus.REMOVED,
            )
            .order_by(OrganizerMembership.since, OrganizerMembership.id)
            .limit(limit)
            .offset(offset)
        )
    )


async def list_organizers(
    session: AsyncSession, user_id: UUID, limit: int, offset: int
) -> list[Organizer]:
    return list(
        await session.scalars(
            select(Organizer)
            .join(OrganizerMembership)
            .where(
                OrganizerMembership.user_id == user_id,
                OrganizerMembership.status == MembershipStatus.ACTIVE,
            )
            .order_by(Organizer.created_at, Organizer.id)
            .limit(limit)
            .offset(offset)
        )
    )


async def list_invitations(
    session: AsyncSession, organizer_id: UUID, limit: int, offset: int
) -> list[OrganizerInvitation]:
    return list(
        await session.scalars(
            select(OrganizerInvitation)
            .where(
                OrganizerInvitation.organizer_id == organizer_id,
            )
            .order_by(OrganizerInvitation.created_at, OrganizerInvitation.id)
            .limit(limit)
            .offset(offset)
        )
    )


async def get_invitation(session: AsyncSession, invitation_id: UUID) -> OrganizerInvitation | None:
    return await session.get(OrganizerInvitation, invitation_id, populate_existing=True)


async def expire_invitations(
    session: AsyncSession, organizer_id: UUID, user_id: UUID, now: datetime
) -> None:
    await session.execute(
        update(OrganizerInvitation)
        .where(
            OrganizerInvitation.organizer_id == organizer_id,
            OrganizerInvitation.user_id == user_id,
            OrganizerInvitation.accepted_at.is_(None),
            OrganizerInvitation.expires_at > now,
        )
        .values(expires_at=now)
    )
