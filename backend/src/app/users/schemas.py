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


class UserProfileUpdate(CamelModel):
    name: str | None = Field(default=None, max_length=255)
    locale: Language | None = None
    timezone: str | None = Field(default=None, max_length=64)
    notifications_enabled: bool | None = None

    @field_validator("name")
    @classmethod
    def normalize_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value.strip()
        if not normalized:
            raise ValueError("Name cannot be blank")
        return normalized

    @field_validator("timezone")
    @classmethod
    def validate_timezone(cls, value: str | None) -> str | None:
        if value is None:
            return None
        try:
            ZoneInfo(value)
        except ZoneInfoNotFoundError as exc:
            raise ValueError("Unknown time zone") from exc
        return value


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
