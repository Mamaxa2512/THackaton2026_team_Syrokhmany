from datetime import datetime
from typing import Literal, Self
from uuid import UUID

from pydantic import EmailStr, Field, model_validator

from app.core.schemas import CamelModel
from app.organizers.enums import EventRole, MembershipStatus, OrganizerRole, OrgStatus


class OrganizerCreate(CamelModel):
    name: str = Field(min_length=1, max_length=200, pattern=r"\S")
    slug: str = Field(min_length=1, max_length=160, pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
    description: str | None = Field(default=None, max_length=10000)
    logo_url: str | None = Field(default=None, max_length=500)


class OrganizerRead(OrganizerCreate):
    id: UUID
    status: OrgStatus
    created_at: datetime


class OrganizerSummary(CamelModel):
    """The part of an organizer that other resources embed."""

    id: UUID
    name: str
    slug: str
    description: str | None
    logo_url: str | None


class MemberRead(CamelModel):
    id: UUID
    organizer_id: UUID
    user_id: UUID
    role: OrganizerRole
    status: MembershipStatus
    since: datetime


class MemberUpdate(CamelModel):
    role: OrganizerRole


class EventStaffRead(CamelModel):
    id: UUID
    event_id: UUID
    user_id: UUID
    role: EventRole
    since: datetime


class EventStaffMemberRead(CamelModel):
    id: UUID
    event_id: UUID
    user_id: UUID
    name: str | None
    email: str
    role_label: str | None
    checked_in_at: datetime | None


class EventStaffList(CamelModel):
    items: list[EventStaffMemberRead]
    total: int
    checked_in_count: int


class EventStaffCreate(CamelModel):
    email: EmailStr
    role_label: str = Field(default="Staff", min_length=1, max_length=120)


class EventStaffUpdate(CamelModel):
    checked_in: bool | None = None
    role_label: str | None = Field(default=None, min_length=1, max_length=120, pattern=r"\S")

    @model_validator(mode="after")
    def require_a_change(self) -> Self:
        fields = set(self.model_fields_set)
        if not {"checked_in", "role_label"} & fields:
            raise ValueError("At least one of checkedIn or roleLabel is required")
        if "checked_in" in fields and self.checked_in is None:
            raise ValueError("checkedIn must be true or false when provided")
        return self


class InvitationCreate(CamelModel):
    email: EmailStr
    role: OrganizerRole


class InvitationRead(CamelModel):
    id: UUID
    organizer_id: UUID
    user_id: UUID
    role: OrganizerRole
    created_at: datetime
    expires_at: datetime
    accepted_at: datetime | None


class InvitationAccept(CamelModel):
    status: Literal["ACCEPTED"]
    token: str = Field(min_length=43, max_length=128)
