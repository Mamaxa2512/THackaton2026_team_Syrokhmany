from uuid import UUID, uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.constants import SESSION_COOKIE_NAME
from app.organizers.enums import MembershipStatus, OrganizerRole, OrgStatus
from app.organizers.models import Organizer, OrganizerInvitation, OrganizerMembership
from tests import factories
from tests.support import FakeEmailSender, FrozenClock


async def login(
    client: AsyncClient,
    session: AsyncSession,
    clock: FrozenClock,
    email: str,
) -> UUID:
    user = await factories.create_user(session, email=email)
    token = uuid4().hex
    await factories.create_auth_session(session, user, token=token, now=clock.now())
    client.cookies.set(SESSION_COOKIE_NAME, token)
    return user.id


async def team(client: AsyncClient) -> str:
    response = await client.post(
        "/api/v1/organizers",
        json={
            "name": "Telekom Events",
            "slug": f"team-{uuid4().hex}",
        },
    )
    assert response.status_code == 201, response.text
    assert response.headers["location"].endswith(response.json()["id"])
    return str(response.json()["id"])


async def invite(
    client: AsyncClient,
    sender: FakeEmailSender,
    organizer_id: str,
    email: str = "guest@example.com",
    role: str = "MANAGER",
) -> tuple[str, str]:
    response = await client.post(
        f"/api/v1/organizers/{organizer_id}/invitations",
        json={
            "email": email,
            "role": role,
        },
    )
    assert response.status_code == 201, response.text
    assert "Telekom Events" in sender.messages[-1].text
    token = sender.messages[-1].text.split("#token=")[1].split()[0]
    assert token not in response.text
    return str(response.json()["id"]), token


async def recipient_login(
    client: AsyncClient,
    session: AsyncSession,
    clock: FrozenClock,
    email: str = "guest@example.com",
) -> UUID:
    from app.users.service import UserService

    users = UserService(session)
    user = await users.get_by_email(email)
    assert user is not None
    await users.mark_signed_in(user, clock.now())
    token = uuid4().hex
    await factories.create_auth_session(session, user, token=token, now=clock.now())
    client.cookies.set(SESSION_COOKIE_NAME, token)
    return user.id


async def test_create_owner_slug_and_auth(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    assert (
        await client.post("/api/v1/organizers", json={"name": "Team", "slug": "team"})
    ).status_code == 401
    owner = await login(client, db_session, clock, "owner@example.com")
    organizer_id = await team(client)
    members = await client.get(f"/api/v1/organizers/{organizer_id}/members")
    assert len(members.json()) == 1
    assert members.json()[0]["userId"] == str(owner)
    assert members.json()[0]["role"] == "OWNER"
    slug = (await client.get(f"/api/v1/organizers/{organizer_id}")).json()["slug"]
    duplicate = await client.post("/api/v1/organizers", json={"name": "Other", "slug": slug})
    assert duplicate.status_code == 409
    assert len((await client.get("/api/v1/users/me/organizers")).json()) == 1
    assert (
        await client.get(f"/api/v1/organizers/{organizer_id}/members?limit=101")
    ).status_code == 422


async def test_accept_single_use_and_team_access(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
    email_sender: FakeEmailSender,
) -> None:
    await login(client, db_session, clock, "owner@example.com")
    organizer_id = await team(client)
    invitation_id, token = await invite(client, email_sender, organizer_id)
    stored = await db_session.get(OrganizerInvitation, UUID(invitation_id))
    assert stored is not None and stored.token_hash != token
    assert len(stored.token_hash) == 64
    await recipient_login(client, db_session, clock)
    assert (await client.get(f"/api/v1/organizers/{organizer_id}")).status_code == 403
    payload = {"status": "ACCEPTED", "token": token}
    response = await client.patch(f"/api/v1/invitations/{invitation_id}", json=payload)
    assert response.status_code == 200, response.text
    assert response.json()["acceptedAt"] is not None
    assert (await client.get(f"/api/v1/organizers/{organizer_id}")).status_code == 200
    assert len((await client.get("/api/v1/users/me/organizers")).json()) == 1
    assert (
        await client.patch(f"/api/v1/invitations/{invitation_id}", json=payload)
    ).status_code == 409


@pytest.mark.parametrize(
    "case", ["wrong_account", "wrong_token", "expired", "suspended", "reinvite", "removed"]
)
async def test_unusable_invites(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
    email_sender: FakeEmailSender,
    case: str,
) -> None:
    await login(client, db_session, clock, "owner@example.com")
    organizer_id = await team(client)
    invitation_id, token = await invite(client, email_sender, organizer_id)
    if case == "reinvite":
        await invite(client, email_sender, organizer_id)
    if case == "removed":
        members = (await client.get(f"/api/v1/organizers/{organizer_id}/members")).json()
        guest = next(m for m in members if m["role"] == "MANAGER")
        assert (
            await client.delete(f"/api/v1/organizers/{organizer_id}/members/{guest['userId']}")
        ).status_code == 204
    if case == "suspended":
        organizer = await db_session.get(Organizer, UUID(organizer_id))
        assert organizer is not None
        organizer.status = OrgStatus.SUSPENDED
        await db_session.flush()
    if case == "wrong_account":
        await login(client, db_session, clock, "stranger@example.com")
    else:
        await recipient_login(client, db_session, clock)
    if case == "wrong_token":
        token = "x" * 43
    if case == "expired":
        clock.advance(hours=72)
    response = await client.patch(
        f"/api/v1/invitations/{invitation_id}",
        json={
            "status": "ACCEPTED",
            "token": token,
        },
    )
    assert response.status_code == (
        403 if case in {"wrong_account", "wrong_token", "suspended"} else 409
    )
    invitation = await db_session.get(OrganizerInvitation, UUID(invitation_id))
    assert invitation is not None and invitation.accepted_at is None


@pytest.mark.parametrize("role", ["MEMBER", "MANAGER"])
async def test_members_cannot_manage_team(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
    email_sender: FakeEmailSender,
    role: str,
) -> None:
    owner = await login(client, db_session, clock, "owner@example.com")
    organizer_id = await team(client)
    invitation_id, token = await invite(client, email_sender, organizer_id, role=role)
    await recipient_login(client, db_session, clock)
    await client.patch(
        f"/api/v1/invitations/{invitation_id}", json={"status": "ACCEPTED", "token": token}
    )
    assert (
        await client.post(
            f"/api/v1/organizers/{organizer_id}/invitations",
            json={
                "email": "another@example.com",
                "role": "MEMBER",
            },
        )
    ).status_code == 403
    assert (await client.get(f"/api/v1/organizers/{organizer_id}/invitations")).status_code == 403
    path = f"/api/v1/organizers/{organizer_id}/members/{owner}"
    assert (await client.patch(path, json={"role": "MEMBER"})).status_code == 403
    assert (await client.delete(path)).status_code == 403


async def test_last_owner_and_admin_escalation(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
    email_sender: FakeEmailSender,
) -> None:
    owner = await login(client, db_session, clock, "owner@example.com")
    owner_cookie = client.cookies.get(SESSION_COOKIE_NAME)
    organizer_id = await team(client)
    owner_path = f"/api/v1/organizers/{organizer_id}/members/{owner}"
    assert (await client.delete(owner_path)).status_code == 409
    assert (await client.patch(owner_path, json={"role": "MEMBER"})).status_code == 409
    invitation_id, token = await invite(client, email_sender, organizer_id, role="ADMIN")
    admin = await recipient_login(client, db_session, clock)
    await client.patch(
        f"/api/v1/invitations/{invitation_id}", json={"status": "ACCEPTED", "token": token}
    )
    path = f"/api/v1/organizers/{organizer_id}/members/{admin}"
    assert (await client.patch(path, json={"role": "OWNER"})).status_code == 403
    assert (
        await client.post(
            f"/api/v1/organizers/{organizer_id}/invitations",
            json={
                "email": "another@example.com",
                "role": "OWNER",
            },
        )
    ).status_code == 403
    await invite(client, email_sender, organizer_id, email="another@example.com", role="MEMBER")
    client.cookies.set(SESSION_COOKIE_NAME, owner_cookie)
    assert (await client.patch(path, json={"role": "OWNER"})).status_code == 200
    assert (await client.delete(owner_path)).status_code == 204
    assert (await client.get(f"/api/v1/organizers/{organizer_id}")).status_code == 403


async def test_other_team_isolation(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    owner = await login(client, db_session, clock, "owner@example.com")
    organizer_id = await team(client)
    await login(client, db_session, clock, "other@example.com")
    await team(client)
    assert (await client.get(f"/api/v1/organizers/{organizer_id}/members")).status_code == 403
    assert (
        await client.patch(
            f"/api/v1/organizers/{organizer_id}/members/{owner}", json={"role": "MEMBER"}
        )
    ).status_code == 403


async def test_removal_and_reinvitation(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
    email_sender: FakeEmailSender,
) -> None:
    await login(client, db_session, clock, "owner@example.com")
    owner_cookie = client.cookies.get(SESSION_COOKIE_NAME)
    organizer_id = await team(client)
    invitation_id, token = await invite(client, email_sender, organizer_id)
    guest_id = await recipient_login(client, db_session, clock)
    guest_cookie = client.cookies.get(SESSION_COOKIE_NAME)
    await client.patch(
        f"/api/v1/invitations/{invitation_id}", json={"status": "ACCEPTED", "token": token}
    )
    client.cookies.set(SESSION_COOKIE_NAME, owner_cookie)
    assert (
        await client.post(
            f"/api/v1/organizers/{organizer_id}/invitations",
            json={
                "email": "guest@example.com",
                "role": "MEMBER",
            },
        )
    ).status_code == 409
    assert (
        await client.delete(f"/api/v1/organizers/{organizer_id}/members/{guest_id}")
    ).status_code == 204
    client.cookies.set(SESSION_COOKIE_NAME, guest_cookie)
    assert (await client.get(f"/api/v1/organizers/{organizer_id}")).status_code == 403
    client.cookies.set(SESSION_COOKIE_NAME, owner_cookie)
    second_id, second_token = await invite(client, email_sender, organizer_id, role="MEMBER")
    client.cookies.set(SESSION_COOKIE_NAME, guest_cookie)
    assert (
        await client.patch(
            f"/api/v1/invitations/{second_id}",
            json={
                "status": "ACCEPTED",
                "token": second_token,
            },
        )
    ).status_code == 200
    rows = list(
        await db_session.scalars(
            select(OrganizerMembership).where(
                OrganizerMembership.organizer_id == UUID(organizer_id),
                OrganizerMembership.user_id == guest_id,
            )
        )
    )
    assert len(rows) == 1
    assert rows[0].status == MembershipStatus.ACTIVE
    assert rows[0].role == OrganizerRole.MEMBER


async def test_invited_new_user_signs_in_with_code(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
    email_sender: FakeEmailSender,
) -> None:
    from tests.auth.helpers import sign_in

    await login(client, db_session, clock, "owner@example.com")
    organizer_id = await team(client)
    invitation_id, token = await invite(client, email_sender, organizer_id)
    client.cookies.clear()
    assert (
        await client.patch(
            f"/api/v1/invitations/{invitation_id}",
            json={
                "status": "ACCEPTED",
                "token": token,
            },
        )
    ).status_code == 401
    assert (await sign_in(client, email_sender, email="guest@example.com")).status_code == 201
    accepted = await client.patch(
        f"/api/v1/invitations/{invitation_id}",
        json={
            "status": "ACCEPTED",
            "token": token,
        },
    )
    assert accepted.status_code == 200
    assert (await client.get("/api/v1/users/me/organizers")).json()[0]["id"] == organizer_id


async def test_pending_account_cannot_create_team(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    from app.users.models import UserStatus

    user = await factories.create_user(db_session, status=UserStatus.PENDING)
    await factories.create_auth_session(db_session, user, now=clock.now())
    client.cookies.set(SESSION_COOKIE_NAME, "test-session-token")
    response = await client.post("/api/v1/organizers", json={"name": "Team", "slug": "team"})
    assert response.status_code == 403


async def test_email_failure_rolls_back_invitation(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    from app.core.config import get_settings
    from app.organizers.schemas import InvitationCreate
    from app.organizers.service import OrganizerService
    from app.users.service import UserService

    owner_id = await login(client, db_session, clock, "owner@example.com")
    organizer_id = await team(client)
    owner = await UserService(db_session).get_for_session(owner_id)
    assert owner is not None
    with pytest.raises(RuntimeError, match="SMTP is down"):
        async with db_session.begin_nested():
            await OrganizerService(db_session).create_invitation(
                UUID(organizer_id),
                InvitationCreate(email="guest@example.com", role=OrganizerRole.MEMBER),
                owner,
                clock.now(),
                get_settings(),
                FakeEmailSender(fail=True),
            )
    assert (await client.get(f"/api/v1/organizers/{organizer_id}/invitations")).json() == []
    assert len((await client.get(f"/api/v1/organizers/{organizer_id}/members")).json()) == 1


async def test_role_dependency_and_suspended_team(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
) -> None:
    from app.core.errors import Forbidden
    from app.organizers.dependencies import require_org_role
    from app.organizers.service import OrganizerService
    from app.users.service import UserService

    owner_id = await login(client, db_session, clock, "owner@example.com")
    organizer_id = UUID(await team(client))
    owner = await UserService(db_session).get_for_session(owner_id)
    assert owner is not None
    dependency = require_org_role(OrganizerRole.OWNER)
    organizer_service = OrganizerService(db_session)
    assert (await dependency(organizer_id, organizer_service, owner)).role == OrganizerRole.OWNER
    organizer = await db_session.get(Organizer, organizer_id)
    assert organizer is not None
    organizer.status = OrgStatus.SUSPENDED
    await db_session.flush()
    with pytest.raises(Forbidden):
        await dependency(organizer_id, organizer_service, owner)
