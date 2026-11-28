"""Pydantic schemas for participation."""

from datetime import datetime
from uuid import UUID

from app.core.schemas import CamelModel
from app.participation.enums import RegistrationStatus


class RegistrationRead(CamelModel):
    id: UUID
    event_id: UUID
    user_id: UUID
    status: RegistrationStatus
    created_at: datetime
    checked_in_at: datetime | None
