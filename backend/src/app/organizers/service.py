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
from app.organizers import repository
from app.organizers.enums import MembershipStatus, OrganizerRole, OrgStatus
from app.organizers.models import Organizer, OrganizerInvitation, OrganizerMembership
from app.organizers.schemas import (
    InvitationCreate,
    InvitationRead,
    MemberRead,
    OrganizerCreate,
    OrganizerRead,
)
from app.users import service as users
from app.users.schemas import UserRead

ALL_ROLES = frozenset(OrganizerRole)
MANAGE_ROLES = frozenset({OrganizerRole.OWNER, OrganizerRole.ADMIN})


def require_active(user: UserRead) -> None:
    if user.status != "ACTIVE":
        raise Forbidden("An active account is required", code="inactive_user")


async def require_role(
    session: AsyncSession,
    organizer_id: UUID,
    user: UserRead,
    roles: frozenset[OrganizerRole],
    *,
    lock: bool = False,
) -> MemberRead:
    require_active(user)
    organizer = await repository.get_organizer(session, organizer_id, lock=lock)
    if organizer is None:
        raise NotFound("Organizer not found")
    member = await repository.get_member(session, organizer_id, user.id)
    if (
        organizer.status != OrgStatus.ACTIVE
        or member is None
        or member.status != MembershipStatus.ACTIVE
        or member.role not in roles
    ):
        raise Forbidden("Insufficient team permissions", code="organizer_access_denied")
    return MemberRead.model_validate(member)


def check_role_assignment(actor: MemberRead, role: OrganizerRole) -> None:
    if actor.role != OrganizerRole.OWNER and role in MANAGE_ROLES:
        raise Forbidden("Only an owner can manage owners and admins")


async def create_organizer(
    session: AsyncSession,
    payload: OrganizerCreate,
    user: UserRead,
    now: datetime,
) -> OrganizerRead:
    require_active(user)
    try:
        async with session.begin_nested():
            organizer = Organizer(**payload.model_dump(), created_at=now)
            await repository.add(session, organizer)
            await repository.add(
                session,
                OrganizerMembership(
                    organizer_id=organizer.id,
                    user_id=user.id,
                    role=OrganizerRole.OWNER,
                    status=MembershipStatus.ACTIVE,
                    since=now,
                ),
            )
    except IntegrityError as exc:
        raise Conflict("Organizer slug is already in use", code="organizer_slug_conflict") from exc
    return OrganizerRead.model_validate(organizer)


async def get_organizer(
    session: AsyncSession,
    organizer_id: UUID,
    user: UserRead,
) -> OrganizerRead:
    await require_role(session, organizer_id, user, ALL_ROLES)
    organizer = await repository.get_organizer(session, organizer_id)
    return OrganizerRead.model_validate(organizer)


async def list_organizers(
    session: AsyncSession,
    user: UserRead,
    limit: int,
    offset: int,
) -> list[OrganizerRead]:
    require_active(user)
    return [
        OrganizerRead.model_validate(row)
        for row in await repository.list_organizers(session, user.id, limit, offset)
    ]


async def list_members(
    session: AsyncSession,
    organizer_id: UUID,
    user: UserRead,
    limit: int,
    offset: int,
) -> list[MemberRead]:
    await require_role(session, organizer_id, user, ALL_ROLES)
    return [
        MemberRead.model_validate(row)
        for row in await repository.list_members(session, organizer_id, limit, offset)
    ]


async def change_member(
    session: AsyncSession,
    organizer_id: UUID,
    user_id: UUID,
    user: UserRead,
    role: OrganizerRole | None,
    now: datetime,
) -> MemberRead:
    actor = await require_role(session, organizer_id, user, MANAGE_ROLES, lock=True)
    member = await repository.get_member(session, organizer_id, user_id)
    if member is None or member.status == MembershipStatus.REMOVED:
        raise NotFound("Member not found")
    # Check the last-owner invariant even when the owner removes themselves.
    if (
        member.role == OrganizerRole.OWNER
        and member.status == MembershipStatus.ACTIVE
        and role != OrganizerRole.OWNER
        and await repository.owner_count(session, organizer_id) == 1
    ):
        raise Conflict("The last owner cannot be removed or demoted", code="last_owner")
    check_role_assignment(actor, member.role)
    if role is not None:
        check_role_assignment(actor, role)
        if member.status != MembershipStatus.ACTIVE:
            raise Conflict("Reinvite this user to change their pending role")
        member.role = role
    else:
        member.status = MembershipStatus.REMOVED
    await repository.expire_invitations(session, organizer_id, user_id, now)
    await session.flush()
    return MemberRead.model_validate(member)


async def create_invitation(
    session: AsyncSession,
    organizer_id: UUID,
    payload: InvitationCreate,
    user: UserRead,
    now: datetime,
    settings: Settings,
    sender: EmailSender,
) -> InvitationRead:
    actor = await require_role(session, organizer_id, user, MANAGE_ROLES, lock=True)
    check_role_assignment(actor, payload.role)
    recipient = await users.get_invitation_recipient(session, str(payload.email))
    member = await repository.get_member(session, organizer_id, recipient.id)
    if member is not None:
        if member.status == MembershipStatus.ACTIVE:
            raise Conflict("User is already a team member", code="already_member")
        check_role_assignment(actor, member.role)
    await repository.expire_invitations(session, organizer_id, recipient.id, now)
    if member is None:
        member = OrganizerMembership(
            organizer_id=organizer_id,
            user_id=recipient.id,
            role=payload.role,
            status=MembershipStatus.INVITED,
            since=now,
        )
        await repository.add(session, member)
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
    await repository.add(session, invitation)
    organizer = await repository.get_organizer(session, organizer_id)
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
                f"This link expires at {invitation.expires_at.isoformat()} and can be used once."
            ),
        )
    )
    return InvitationRead.model_validate(invitation)


async def list_invitations(
    session: AsyncSession,
    organizer_id: UUID,
    user: UserRead,
    limit: int,
    offset: int,
) -> list[InvitationRead]:
    await require_role(session, organizer_id, user, MANAGE_ROLES)
    return [
        InvitationRead.model_validate(row)
        for row in await repository.list_invitations(session, organizer_id, limit, offset)
    ]


async def accept_invitation(
    session: AsyncSession,
    invitation_id: UUID,
    token: str,
    user: UserRead,
    now: datetime,
) -> InvitationRead:
    require_active(user)
    invitation = await repository.get_invitation(session, invitation_id)
    if invitation is None:
        raise NotFound("Invitation not found")
    organizer = await repository.get_organizer(session, invitation.organizer_id, lock=True)
    # Refresh after acquiring the team lock: accepts, reinvites and removal serialize.
    invitation = await repository.get_invitation(session, invitation_id)
    if invitation is None or organizer is None:
        raise NotFound("Invitation not found")
    if invitation.user_id != user.id or not hmac.compare_digest(
        invitation.token_hash,
        hashlib.sha256(token.encode()).hexdigest(),
    ):
        raise Forbidden(
            "Invitation does not match this account or token", code="invalid_invitation"
        )
    if organizer.status != OrgStatus.ACTIVE:
        raise Forbidden("This team is suspended")
    if invitation.accepted_at is not None or invitation.expires_at <= now:
        raise Conflict("Invitation has expired or was already used", code="invitation_unavailable")
    member = await repository.get_member(session, organizer.id, user.id)
    if member is None or member.status != MembershipStatus.INVITED:
        raise Conflict("Invitation is no longer available", code="invitation_unavailable")
    member.status = MembershipStatus.ACTIVE
    member.role = invitation.role
    member.since = now
    invitation.accepted_at = now
    await session.flush()
    return InvitationRead.model_validate(invitation)
