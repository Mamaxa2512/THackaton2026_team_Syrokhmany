"""Pydantic schemas for the `users` domain."""

from datetime import datetime
from uuid import UUID

from app.core.enums import Language
from app.core.schemas import CamelModel
from app.users.models import GlobalRole, UserStatus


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
