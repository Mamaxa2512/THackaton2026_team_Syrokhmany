"""Independent edge tests for the user-service side of the auth hardening."""

import threading
from uuid import UUID, uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.constants import SESSION_COOKIE_NAME
from app.core.errors import Forbidden, Unauthorized
from app.core.security import hash_password, password_matches
from app.organizers.enums import MembershipStatus, OrganizerRole
from app.organizers.models import OrganizerMembership
from app.users import service
from app.users.models import User, UserStatus
from app.users.repository import UserRepository
from app.users.service import UserService
from tests.auth.helpers import sign_in as code_sign_in
from tests.factories import create_auth_session, create_user
from tests.support import FakeEmailSender, FrozenClock
from tests.utils import assert_response

EMAIL = "race@example.com"
NO_HASH_EMAIL = "no-hash@example.com"
HASHED_EMAIL = "hashed@example.com"
PASSWORD = "correct-horse-battery"
WRONG_PASSWORD = "wrong-horse-battery"
OLD_PASSWORD = "old-password-123"
NEW_PASSWORD = "new-password-456"
FINAL_PASSWORD = "final-password-789"


async def test_authentication_always_verifies_an_argon2_hash(
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[tuple[str, str]] = []
    real_password_matches = password_matches

    def spy(password: str, password_hash: str) -> bool:
        calls.append((password, password_hash))
        return real_password_matches(password, password_hash)

    monkeypatch.setattr(service, "password_matches", spy)
    users = UserService(db_session)

    assert await users.authenticate_with_password("nobody@example.com", PASSWORD) is None
    assert len(calls) == 1
    assert calls[0][0] == PASSWORD
    assert calls[0][1].startswith("$argon2id$")

    await create_user(db_session, email=NO_HASH_EMAIL)
    assert await users.authenticate_with_password(NO_HASH_EMAIL, PASSWORD) is None
    assert len(calls) == 2
    assert calls[1][1].startswith("$argon2id$")

    stored_hash = hash_password(PASSWORD)
    hashed = await create_user(
        db_session,
        email=HASHED_EMAIL,
        password_hash=stored_hash,
    )
    assert await users.authenticate_with_password(HASHED_EMAIL, WRONG_PASSWORD) is None
    assert len(calls) == 3
    assert calls[2] == (WRONG_PASSWORD, stored_hash)

    found = await users.authenticate_with_password(HASHED_EMAIL, PASSWORD)
    assert found is not None
    assert found.id == hashed.id
    assert len(calls) == 4
    assert calls[3] == (PASSWORD, stored_hash)


async def test_authenticate_with_password_normalizes_the_email(
    db_session: AsyncSession,
) -> None:
    user = await create_user(
        db_session,
        email="foo@example.com",
        password_hash=hash_password(PASSWORD),
    )

    found = await UserService(db_session).authenticate_with_password(
        "  Foo@Example.COM ",
        PASSWORD,
    )

    assert found is not None
    assert found.id == user.id


async def test_change_password_verifies_off_the_event_loop_once(
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    user = await create_user(
        db_session,
        email=EMAIL,
        password_hash=hash_password(OLD_PASSWORD),
    )
    main_thread = threading.get_ident()
    calls: list[int] = []
    real_password_matches = password_matches

    def spy(password: str, password_hash: str) -> bool:
        calls.append(threading.get_ident())
        return real_password_matches(password, password_hash)

    monkeypatch.setattr(service, "password_matches", spy)

    await UserService(db_session).change_password(
        user.id,
        current_password=OLD_PASSWORD,
        new_password=NEW_PASSWORD,
    )

    assert len(calls) == 1
    assert calls[0] != main_thread, "argon2 verification must run off the event loop"
    await db_session.refresh(user)
    assert user.password_hash is not None
    assert password_matches(NEW_PASSWORD, user.password_hash)
    assert not password_matches(OLD_PASSWORD, user.password_hash)


@pytest.mark.parametrize("current_password", ["not-the-password", None])
async def test_change_password_keeps_invalid_password_behavior_off_loop(
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
    current_password: str | None,
) -> None:
    user = await create_user(
        db_session,
        email=EMAIL,
        password_hash=hash_password(OLD_PASSWORD),
    )
    original_hash = user.password_hash
    main_thread = threading.get_ident()
    calls: list[int] = []
    real_password_matches = password_matches

    def spy(password: str, password_hash: str) -> bool:
        calls.append(threading.get_ident())
        return real_password_matches(password, password_hash)

    monkeypatch.setattr(service, "password_matches", spy)

    with pytest.raises(Unauthorized) as exc_info:
        await UserService(db_session).change_password(
            user.id,
            current_password=current_password,
            new_password=NEW_PASSWORD,
        )

    assert exc_info.value.status_code == 401
    assert exc_info.value.code == "invalid_password"
    assert len(calls) == 1
    assert calls[0] != main_thread
    await db_session.refresh(user)
    assert user.password_hash == original_hash


async def test_password_hashing_runs_off_the_event_loop(
    transactional_client: AsyncClient,
    db_session: AsyncSession,
    email_sender: FakeEmailSender,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    user = await create_user(
        db_session,
        email=EMAIL,
        password_hash=hash_password(OLD_PASSWORD),
    )
    main_thread = threading.get_ident()
    calls: list[int] = []
    real_hash_password = service.hash_password

    def spy(password: str) -> str:
        calls.append(threading.get_ident())
        return real_hash_password(password)

    monkeypatch.setattr(service, "hash_password", spy)

    await UserService(db_session).change_password(
        user.id,
        current_password=OLD_PASSWORD,
        new_password=NEW_PASSWORD,
    )

    assert len(calls) == 1
    assert calls[0] != main_thread, "change_password must hash off the event loop"

    code_response = await transactional_client.post(
        "/api/v1/auth/password-reset-codes",
        json={"email": EMAIL},
    )
    assert_response(code_response, 202)
    code = email_sender.last_code()
    reset = await transactional_client.post(
        "/api/v1/auth/password-resets",
        json={"email": EMAIL, "code": code, "newPassword": FINAL_PASSWORD},
    )

    assert_response(reset, 204)
    assert len(calls) == 2
    assert calls[1] != main_thread, "password reset must hash off the event loop"
    stored = await db_session.scalar(
        select(User).where(User.id == user.id).execution_options(populate_existing=True)
    )
    assert stored is not None
    assert password_matches(FINAL_PASSWORD, stored.password_hash or "")


async def test_get_or_create_pending_returns_existing_without_inserting(
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    existing = await create_user(db_session, email=EMAIL)

    async def fail_create(self: UserRepository, email: str) -> User:
        raise AssertionError("an existing user must not be inserted again")

    monkeypatch.setattr(UserRepository, "create", fail_create)

    found = await UserService(db_session).get_or_create_pending("  RACE@Example.COM ")

    assert found.id == existing.id
    count = await db_session.scalar(
        select(func.count()).select_from(User).where(User.email == existing.email)
    )
    assert count == 1


async def test_get_or_create_pending_uses_a_savepoint_after_a_stale_miss(
    db_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    existing = await create_user(db_session, email=EMAIL)
    original_find = UserRepository.find_by_email
    calls = 0

    async def find_by_email(self: UserRepository, email: str) -> User | None:
        nonlocal calls
        calls += 1
        if calls == 1:
            return None
        return await original_find(self, email)

    monkeypatch.setattr(UserRepository, "find_by_email", find_by_email)

    found = await UserService(db_session).get_or_create_pending(EMAIL)

    assert found.id == existing.id
    assert calls >= 2
    count = await db_session.scalar(
        select(func.count()).select_from(User).where(User.email == existing.email)
    )
    assert count == 1
    # The failed savepoint must not poison the request session.
    assert await db_session.scalar(select(func.count()).select_from(User)) == 1


@pytest.mark.parametrize("status", [UserStatus.BLOCKED, UserStatus.DELETED])
async def test_get_invitation_recipient_rejects_unavailable_users(
    db_session: AsyncSession,
    status: UserStatus,
) -> None:
    await create_user(db_session, email=EMAIL, status=status)

    with pytest.raises(Forbidden) as exc_info:
        await UserService(db_session).get_invitation_recipient(EMAIL)

    assert exc_info.value.status_code == 403
    assert exc_info.value.code == "recipient_unavailable"


async def test_get_invitation_recipient_creates_a_pending_user(
    db_session: AsyncSession,
) -> None:
    email = "new-person@example.com"

    recipient = await UserService(db_session).get_invitation_recipient(email)

    assert recipient.email == email
    assert recipient.status is UserStatus.PENDING
    stored = await db_session.scalar(select(User).where(User.email == email))
    assert stored is not None
    assert stored.status is UserStatus.PENDING
    count = await db_session.scalar(
        select(func.count()).select_from(User).where(User.email == email)
    )
    assert count == 1


async def test_organizer_invitation_flow_still_accepts_after_the_simplification(
    client: AsyncClient,
    db_session: AsyncSession,
    clock: FrozenClock,
    email_sender: FakeEmailSender,
) -> None:
    owner = await create_user(db_session, email="owner@example.com")
    owner_token = f"owner-{uuid4().hex}"
    await create_auth_session(db_session, owner, token=owner_token, now=clock.now())
    client.cookies.set(SESSION_COOKIE_NAME, owner_token)

    organizer = await client.post(
        "/api/v1/organizers",
        json={"name": "Telekom Events", "slug": f"team-{uuid4().hex}"},
    )
    assert_response(organizer, 201)
    organizer_id = organizer.json()["id"]

    invited = await client.post(
        f"/api/v1/organizers/{organizer_id}/invitations",
        json={"email": "guest@example.com", "role": "MANAGER"},
    )
    assert_response(invited, 201)
    invitation_id = invited.json()["id"]
    token = email_sender.messages[-1].text.split("#token=")[1].split()[0]

    guest = await db_session.scalar(select(User).where(User.email == "guest@example.com"))
    assert guest is not None
    assert guest.status is UserStatus.PENDING

    client.cookies.clear()
    signed_in = await code_sign_in(client, email_sender, email="guest@example.com")
    assert_response(signed_in, 201)

    accepted = await client.patch(
        f"/api/v1/invitations/{invitation_id}",
        json={"status": "ACCEPTED", "token": token},
    )
    assert_response(accepted, 200)
    assert accepted.json()["acceptedAt"] is not None

    membership = await db_session.scalar(
        select(OrganizerMembership).where(
            OrganizerMembership.organizer_id == UUID(organizer_id),
            OrganizerMembership.user_id == guest.id,
        )
    )
    assert membership is not None
    assert membership.status is MembershipStatus.ACTIVE
    assert membership.role is OrganizerRole.MANAGER

    assert (await client.get(f"/api/v1/organizers/{organizer_id}")).status_code == 200
    organizations = (await client.get("/api/v1/users/me/organizers")).json()
    assert organizations[0]["id"] == organizer_id
