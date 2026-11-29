"""Pydantic schemas for the `users` domain."""

from datetime import datetime
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import Field, field_validator

from app.core.enums import Language
from app.core.schemas import CamelModel
from app.core.security import PASSWORD_MAX_LENGTH, PASSWORD_MIN_LENGTH
from app.users.models import GlobalRole, UserStatus


class PasswordUpdate(CamelModel):
    """Set a first password or change an existing one."""

    current_password: str | None = Field(default=None, max_length=PASSWORD_MAX_LENGTH)
    new_password: str = Field(
        min_length=PASSWORD_MIN_LENGTH,
        max_length=PASSWORD_MAX_LENGTH,
    )


class UserUpdate(CamelModel):
    """Body of `PATCH /api/v1/users/me`; every field is optional."""

    name: str | None = Field(default=None, min_length=1, max_length=200)
    locale: Language | None = None
    timezone: str | None = None
    notifications_enabled: bool | None = None

    @field_validator("timezone")
    @classmethod
    def validate_timezone(cls, value: str | None) -> str | None:
        if value is None:
            return None
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise ValueError("timezone must be a valid IANA zone") from exc
        return value


class UserRead(CamelModel):
    id: UUID
    email: str
    name: str | None
    locale: Language
    timezone: str
    global_role: GlobalRole
    status: UserStatus
    notifications_enabled: bool
    email_verified_at: datetime | None

    @property
    def can_receive_notifications(self) -> bool:
        """Whether scheduled notifications may target this user at all."""
        return self.status == UserStatus.ACTIVE and self.notifications_enabled


class PushKeys(CamelModel):
    p256dh: str
    auth: str


class PushSubscriptionCreate(CamelModel):
    """Body of `POST /api/v1/users/me/push-subscriptions` (browser shape)."""

    endpoint: str
    keys: PushKeys


class PushSubscriptionRead(CamelModel):
    id: UUID
    created_at: datetime
