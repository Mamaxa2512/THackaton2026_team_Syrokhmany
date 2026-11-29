"""Queries confined to organizer aggregates."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import exists, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.organizers.enums import MembershipStatus, OrganizerRole, OrgStatus
from app.organizers.models import EventStaff, Organizer, OrganizerInvitation, OrganizerMembership


class OrganizerRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(
        self,
        record: Organizer | OrganizerMembership | EventStaff | OrganizerInvitation,
    ) -> None:
        self._session.add(record)
        await self._session.flush()

    async def get_organizer(self, organizer_id: UUID, *, lock: bool = False) -> Organizer | None:
        query = select(Organizer).where(Organizer.id == organizer_id)
        if lock:
            query = query.with_for_update()
        return await self._session.scalar(query.execution_options(populate_existing=True))

    async def get_member(self, organizer_id: UUID, user_id: UUID) -> OrganizerMembership | None:
        return await self._session.scalar(
            select(OrganizerMembership)
            .where(
                OrganizerMembership.organizer_id == organizer_id,
                OrganizerMembership.user_id == user_id,
            )
            .execution_options(populate_existing=True)
        )

    async def get_event_staff(
        self,
        event_id: UUID,
        user_id: UUID,
        *,
        lock: bool = False,
    ) -> EventStaff | None:
        statement = (
            select(EventStaff)
            .where(
                EventStaff.event_id == event_id,
                EventStaff.user_id == user_id,
            )
            .execution_options(populate_existing=True)
        )
        if lock:
            statement = statement.with_for_update()
        return await self._session.scalar(statement)

    async def list_event_staff(
        self,
        organizer_id: UUID,
        event_id: UUID,
        limit: int,
        offset: int,
    ) -> tuple[list[EventStaff], int, int]:
        active_membership = exists(
            select(OrganizerMembership.id)
            .join(Organizer, Organizer.id == OrganizerMembership.organizer_id)
            .where(
                OrganizerMembership.organizer_id == organizer_id,
                OrganizerMembership.user_id == EventStaff.user_id,
                OrganizerMembership.status == MembershipStatus.ACTIVE,
                Organizer.id == organizer_id,
                Organizer.status == OrgStatus.ACTIVE,
            )
        )
        conditions = (
            EventStaff.event_id == event_id,
            or_(EventStaff.from_organizer_membership.is_(False), active_membership),
        )
        total = await self._session.scalar(
            select(func.count()).select_from(EventStaff).where(*conditions)
        )
        checked_in_count = await self._session.scalar(
            select(func.count())
            .select_from(EventStaff)
            .where(*conditions, EventStaff.checked_in_at.is_not(None))
        )
        items = list(
            await self._session.scalars(
                select(EventStaff)
                .where(*conditions)
                .order_by(EventStaff.since.asc(), EventStaff.id.asc())
                .limit(limit)
                .offset(offset)
            )
        )
        return items, total or 0, checked_in_count or 0

    async def delete_event_staff(self, staff: EventStaff) -> None:
        await self._session.delete(staff)
        await self._session.flush()

    async def owner_count(self, organizer_id: UUID) -> int:
        return int(
            await self._session.scalar(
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
        self, organizer_id: UUID, limit: int, offset: int
    ) -> list[OrganizerMembership]:
        return list(
            await self._session.scalars(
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

    async def list_organizers(self, user_id: UUID, limit: int, offset: int) -> list[Organizer]:
        return list(
            await self._session.scalars(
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

    async def list_member_organizer_ids(self, user_id: UUID) -> list[UUID]:
        return list(
            await self._session.scalars(
                select(Organizer.id)
                .join(OrganizerMembership)
                .where(
                    OrganizerMembership.user_id == user_id,
                    OrganizerMembership.status == MembershipStatus.ACTIVE,
                    Organizer.status == OrgStatus.ACTIVE,
                )
                .order_by(Organizer.name, Organizer.id)
            )
        )

    async def has_manage_membership(self, user_id: UUID, roles: frozenset[OrganizerRole]) -> bool:
        return bool(
            await self._session.scalar(
                select(
                    exists(
                        select(OrganizerMembership.id)
                        .join(Organizer, Organizer.id == OrganizerMembership.organizer_id)
                        .where(
                            OrganizerMembership.user_id == user_id,
                            OrganizerMembership.status == MembershipStatus.ACTIVE,
                            OrganizerMembership.role.in_(roles),
                            Organizer.status == OrgStatus.ACTIVE,
                        )
                    )
                )
            )
        )

    async def list_invitations(
        self, organizer_id: UUID, limit: int, offset: int
    ) -> list[OrganizerInvitation]:
        return list(
            await self._session.scalars(
                select(OrganizerInvitation)
                .where(
                    OrganizerInvitation.organizer_id == organizer_id,
                )
                .order_by(OrganizerInvitation.created_at, OrganizerInvitation.id)
                .limit(limit)
                .offset(offset)
            )
        )

    async def get_invitation(self, invitation_id: UUID) -> OrganizerInvitation | None:
        return await self._session.get(OrganizerInvitation, invitation_id, populate_existing=True)

    async def expire_invitations(self, organizer_id: UUID, user_id: UUID, now: datetime) -> None:
        await self._session.execute(
            update(OrganizerInvitation)
            .where(
                OrganizerInvitation.organizer_id == organizer_id,
                OrganizerInvitation.user_id == user_id,
                OrganizerInvitation.accepted_at.is_(None),
                OrganizerInvitation.expires_at > now,
            )
            .values(expires_at=now)
        )
