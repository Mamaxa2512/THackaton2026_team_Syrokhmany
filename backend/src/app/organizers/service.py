"""Team use cases; caller owns the transaction boundary."""

import hashlib
import hmac
import secrets
from datetime import datetime, timedelta
from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.email import EmailMessage, EmailSender
from app.core.errors import Conflict, Forbidden, NotFound
from app.organizers.enums import EventRole, MembershipStatus, OrganizerRole, OrgStatus
from app.organizers.models import EventStaff, Organizer, OrganizerInvitation, OrganizerMembership
from app.organizers.repository import OrganizerRepository
from app.organizers.schemas import (
    EventStaffCreate,
    EventStaffList,
    EventStaffMemberRead,
    EventStaffRead,
    InvitationCreate,
    InvitationRead,
    MemberRead,
    OrganizerCreate,
    OrganizerRead,
)
from app.users.schemas import UserRead
from app.users.service import UserService

ALL_ROLES = frozenset(OrganizerRole)
MANAGE_ROLES = frozenset({OrganizerRole.OWNER, OrganizerRole.ADMIN})
# Roles that may change resources shared by every team, such as the speaker catalog.
EVENT_MANAGE_ROLES = frozenset({OrganizerRole.OWNER, OrganizerRole.ADMIN, OrganizerRole.MANAGER})


class OrganizerService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._repository = OrganizerRepository(session)
        self._users = UserService(session)

    @staticmethod
    def require_active(user: UserRead) -> None:
        if user.status != "ACTIVE":
            raise Forbidden("An active account is required", code="inactive_user")

    @staticmethod
    def check_role_assignment(actor: MemberRead, role: OrganizerRole) -> None:
        if actor.role != OrganizerRole.OWNER and role in MANAGE_ROLES:
            raise Forbidden("Only an owner can manage owners and admins")

    async def require_any_manage_role(self, user: UserRead) -> None:
        self.require_active(user)
        if not await self._repository.has_manage_membership(user.id, EVENT_MANAGE_ROLES):
            raise Forbidden("Insufficient team permissions", code="organizer_access_denied")

    async def require_role(
        self,
        organizer_id: UUID,
        user: UserRead,
        roles: frozenset[OrganizerRole],
        *,
        lock: bool = False,
    ) -> MemberRead:
        self.require_active(user)
        organizer = await self._repository.get_organizer(organizer_id, lock=lock)
        if organizer is None:
            raise NotFound("Organizer not found")
        member = await self._repository.get_member(organizer_id, user.id)
        if (
            organizer.status != OrgStatus.ACTIVE
            or member is None
            or member.status != MembershipStatus.ACTIVE
            or member.role not in roles
        ):
            raise Forbidden("Insufficient team permissions", code="organizer_access_denied")
        return MemberRead.model_validate(member)

    async def require_event_role(
        self,
        event_id: UUID,
        user: UserRead,
        roles: frozenset[EventRole],
        *,
        organizer_id: UUID | None = None,
    ) -> EventStaffRead:
        """Allow access to a single event through an `EventStaff` assignment."""
        self.require_active(user)
        staff = await self._repository.get_event_staff(event_id, user.id)
        if staff is None or staff.role not in roles:
            raise Forbidden("Insufficient event permissions", code="event_access_denied")
        if staff.from_organizer_membership:
            if organizer_id is None:
                raise Forbidden("Insufficient event permissions", code="event_access_denied")
            await self.require_role(organizer_id, user, ALL_ROLES)
        return EventStaffRead.model_validate(staff)

    async def list_event_staff(
        self,
        organizer_id: UUID,
        event_id: UUID,
        limit: int,
        offset: int,
    ) -> EventStaffList:
        rows, total, checked_in_count = await self._repository.list_event_staff(
            organizer_id,
            event_id,
            limit,
            offset,
        )
        users = await self._users.list_users([row.user_id for row in rows])
        users_by_id = {user.id: user for user in users}
        items = [
            EventStaffMemberRead(
                id=row.id,
                event_id=row.event_id,
                user_id=row.user_id,
                name=(users_by_id[row.user_id].name if row.user_id in users_by_id else None),
                email=users_by_id[row.user_id].email,
                role=row.role,
                role_label=row.role_label,
                since=row.since,
                checked_in_at=row.checked_in_at,
            )
            for row in rows
            if row.user_id in users_by_id
        ]
        return EventStaffList(
            items=items,
            total=total,
            checked_in_count=checked_in_count,
            limit=limit,
            offset=offset,
        )

    async def add_event_staff(
        self,
        event_id: UUID,
        payload: EventStaffCreate,
        now: datetime,
    ) -> EventStaffMemberRead:
        recipient = await self._users.get_invitation_recipient(str(payload.email))
        existing = await self._repository.get_event_staff(event_id, recipient.id, lock=True)
        if existing is not None:
            if not existing.from_organizer_membership:
                raise Conflict("User is already assigned to this event", code="already_event_staff")
            existing.from_organizer_membership = False
            existing.role = payload.role
            existing.role_label = self._normalize_role_label(payload.role_label)
            existing.since = now
            await self._session.flush()
            return await self._to_event_staff_read(existing)

        staff = EventStaff(
            event_id=event_id,
            user_id=recipient.id,
            role=payload.role,
            role_label=self._normalize_role_label(payload.role_label),
            since=now,
        )
        try:
            async with self._session.begin_nested():
                await self._repository.add(staff)
        except IntegrityError as exc:
            raise Conflict(
                "User is already assigned to this event",
                code="already_event_staff",
            ) from exc
        return await self._to_event_staff_read(staff)

    async def remove_event_staff(self, event_id: UUID, user_id: UUID) -> None:
        staff = await self._repository.get_event_staff(event_id, user_id, lock=True)
        if staff is None or staff.from_organizer_membership:
            raise NotFound("Event staff assignment not found")
        await self._repository.delete_event_staff(staff)

    async def set_event_staff_presence(
        self,
        organizer_id: UUID,
        event_id: UUID,
        user_id: UUID,
        *,
        checked_in: bool,
        now: datetime,
        role_label: str | None = None,
        update_role_label: bool = False,
    ) -> EventStaffMemberRead:
        staff = await self._get_or_create_staff_record(
            organizer_id,
            event_id,
            user_id,
            now,
        )
        staff.checked_in_at = now if checked_in else None
        if update_role_label:
            staff.role_label = self._normalize_role_label(role_label)
        await self._session.flush()
        return await self._to_event_staff_read(staff)

    async def set_my_event_staff_presence(
        self,
        organizer_id: UUID,
        event_id: UUID,
        user: UserRead,
        *,
        checked_in: bool,
        now: datetime,
    ) -> EventStaffMemberRead | None:
        if not checked_in:
            existing = await self._repository.get_event_staff(event_id, user.id, lock=True)
            if existing is None:
                return None
        return await self.set_event_staff_presence(
            organizer_id,
            event_id,
            user.id,
            checked_in=checked_in,
            now=now,
        )

    async def _get_or_create_staff_record(
        self,
        organizer_id: UUID,
        event_id: UUID,
        user_id: UUID,
        now: datetime,
    ) -> EventStaff:
        staff = await self._repository.get_event_staff(event_id, user_id, lock=True)
        if staff is not None:
            if staff.from_organizer_membership:
                member = await self._repository.get_member(organizer_id, user_id)
                if member is None or member.status != MembershipStatus.ACTIVE:
                    raise NotFound("Event staff assignment not found")
            return staff

        member = await self._repository.get_member(organizer_id, user_id)
        organizer = await self._repository.get_organizer(organizer_id)
        if (
            member is None
            or member.status != MembershipStatus.ACTIVE
            or organizer is None
            or organizer.status != OrgStatus.ACTIVE
        ):
            raise NotFound("Event staff assignment not found")
        role = EventRole.LEAD if member.role in MANAGE_ROLES else EventRole.STAFF
        staff = EventStaff(
            event_id=event_id,
            user_id=user_id,
            role=role,
            role_label="Organizer team",
            since=now,
            from_organizer_membership=True,
        )
        await self._repository.add(staff)
        return staff

    async def _to_event_staff_read(self, staff: EventStaff) -> EventStaffMemberRead:
        user = await self._users.get_user(staff.user_id)
        return EventStaffMemberRead(
            id=staff.id,
            event_id=staff.event_id,
            user_id=staff.user_id,
            name=user.name,
            email=user.email,
            role=staff.role,
            role_label=staff.role_label,
            since=staff.since,
            checked_in_at=staff.checked_in_at,
        )

    @staticmethod
    def _normalize_role_label(role_label: str | None) -> str | None:
        if role_label is None:
            return None
        normalized = role_label.strip()
        return normalized or None

    async def create_organizer(
        self,
        payload: OrganizerCreate,
        user: UserRead,
        now: datetime,
    ) -> OrganizerRead:
        self.require_active(user)
        try:
            async with self._session.begin_nested():
                organizer = Organizer(**payload.model_dump(), created_at=now)
                await self._repository.add(organizer)
                await self._repository.add(
                    OrganizerMembership(
                        organizer_id=organizer.id,
                        user_id=user.id,
                        role=OrganizerRole.OWNER,
                        status=MembershipStatus.ACTIVE,
                        since=now,
                    )
                )
        except IntegrityError as exc:
            raise Conflict(
                "Organizer slug is already in use", code="organizer_slug_conflict"
            ) from exc
        return OrganizerRead.model_validate(organizer)

    async def get_organizer(
        self,
        organizer_id: UUID,
        user: UserRead,
    ) -> OrganizerRead:
        await self.require_role(organizer_id, user, ALL_ROLES)
        organizer = await self._repository.get_organizer(organizer_id)
        assert organizer is not None
        return OrganizerRead.model_validate(organizer)

    async def list_organizers(
        self,
        user: UserRead,
        limit: int,
        offset: int,
    ) -> list[OrganizerRead]:
        self.require_active(user)
        return [
            OrganizerRead.model_validate(row)
            for row in await self._repository.list_organizers(user.id, limit, offset)
        ]

    async def list_member_organizer_ids(self, user_id: UUID) -> list[UUID]:
        """Active teams the user belongs to; used by higher domains for scoping."""
        return await self._repository.list_member_organizer_ids(user_id)

    async def list_members(
        self,
        organizer_id: UUID,
        user: UserRead,
        limit: int,
        offset: int,
    ) -> list[MemberRead]:
        await self.require_role(organizer_id, user, ALL_ROLES)
        return [
            MemberRead.model_validate(row)
            for row in await self._repository.list_members(organizer_id, limit, offset)
        ]

    async def change_member(
        self,
        organizer_id: UUID,
        user_id: UUID,
        user: UserRead,
        role: OrganizerRole | None,
        now: datetime,
    ) -> MemberRead:
        actor = await self.require_role(organizer_id, user, MANAGE_ROLES, lock=True)
        member = await self._repository.get_member(organizer_id, user_id)
        if member is None or member.status == MembershipStatus.REMOVED:
            raise NotFound("Member not found")
        # Check the last-owner invariant even when the owner removes themselves.
        if (
            member.role == OrganizerRole.OWNER
            and member.status == MembershipStatus.ACTIVE
            and role != OrganizerRole.OWNER
            and await self._repository.owner_count(organizer_id) == 1
        ):
            raise Conflict("The last owner cannot be removed or demoted", code="last_owner")
        self.check_role_assignment(actor, member.role)
        if role is not None:
            self.check_role_assignment(actor, role)
            if member.status != MembershipStatus.ACTIVE:
                raise Conflict("Reinvite this user to change their pending role")
            member.role = role
        else:
            member.status = MembershipStatus.REMOVED
        await self._repository.expire_invitations(organizer_id, user_id, now)
        await self._session.flush()
        return MemberRead.model_validate(member)

    async def create_invitation(
        self,
        organizer_id: UUID,
        payload: InvitationCreate,
        user: UserRead,
        now: datetime,
        settings: Settings,
        sender: EmailSender,
    ) -> InvitationRead:
        actor = await self.require_role(organizer_id, user, MANAGE_ROLES, lock=True)
        self.check_role_assignment(actor, payload.role)
        recipient = await self._users.get_invitation_recipient(str(payload.email))
        member = await self._repository.get_member(organizer_id, recipient.id)
        if member is not None:
            if member.status == MembershipStatus.ACTIVE:
                raise Conflict("User is already a team member", code="already_member")
            self.check_role_assignment(actor, member.role)
        await self._repository.expire_invitations(organizer_id, recipient.id, now)
        if member is None:
            member = OrganizerMembership(
                organizer_id=organizer_id,
                user_id=recipient.id,
                role=payload.role,
                status=MembershipStatus.INVITED,
                since=now,
            )
            await self._repository.add(member)
        else:
            member.role = payload.role
            member.status = MembershipStatus.INVITED
            member.since = now
        token = secrets.token_urlsafe(32)
        invitation = OrganizerInvitation(
            organizer_id=organizer_id,
            user_id=recipient.id,
            role=payload.role,
            token_hash=hashlib.sha256(token.encode()).hexdigest(),
            created_at=now,
            expires_at=now + timedelta(hours=settings.organizer_invitation_ttl_hours),
        )
        await self._repository.add(invitation)
        organizer = await self._repository.get_organizer(organizer_id)
        assert organizer is not None
        # A fragment keeps the secret out of HTTP access logs and Referer headers.
        link = f"{settings.app_url.rstrip('/')}/invitations/{invitation.id}#token={token}"
        await sender.send(
            EmailMessage(
                to=recipient.email,
                subject="Invitation to an organizer team",
                text=(
                    f'The team "{organizer.name}" invites you to join as {payload.role.value}.\n'
                    f"Sign in with this email address and accept your invitation:\n{link}\n"
                    f"This link expires at {invitation.expires_at.isoformat()} "
                    "and can be used once."
                ),
            )
        )
        return InvitationRead.model_validate(invitation)

    async def list_invitations(
        self,
        organizer_id: UUID,
        user: UserRead,
        limit: int,
        offset: int,
    ) -> list[InvitationRead]:
        await self.require_role(organizer_id, user, MANAGE_ROLES)
        return [
            InvitationRead.model_validate(row)
            for row in await self._repository.list_invitations(organizer_id, limit, offset)
        ]

    async def accept_invitation(
        self,
        invitation_id: UUID,
        token: str,
        user: UserRead,
        now: datetime,
    ) -> InvitationRead:
        self.require_active(user)
        invitation = await self._repository.get_invitation(invitation_id)
        if invitation is None:
            raise NotFound("Invitation not found")
        organizer = await self._repository.get_organizer(invitation.organizer_id, lock=True)
        # Refresh after acquiring the team lock: accepts, reinvites and removal serialize.
        invitation = await self._repository.get_invitation(invitation_id)
        if invitation is None or organizer is None:
            raise NotFound("Invitation not found")
        if invitation.user_id != user.id or not hmac.compare_digest(
            invitation.token_hash,
            hashlib.sha256(token.encode()).hexdigest(),
        ):
            raise Forbidden(
                "Invitation does not match this account or token",
                code="invalid_invitation",
            )
        if organizer.status != OrgStatus.ACTIVE:
            raise Forbidden("This team is suspended")
        if invitation.accepted_at is not None or invitation.expires_at <= now:
            raise Conflict(
                "Invitation has expired or was already used",
                code="invitation_unavailable",
            )
        member = await self._repository.get_member(organizer.id, user.id)
        if member is None or member.status != MembershipStatus.INVITED:
            raise Conflict(
                "Invitation is no longer available",
                code="invitation_unavailable",
            )
        member.status = MembershipStatus.ACTIVE
        member.role = invitation.role
        member.since = now
        invitation.accepted_at = now
        await self._session.flush()
        return InvitationRead.model_validate(invitation)
