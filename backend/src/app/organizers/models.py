"""Teams, membership and single-use invitations."""

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import Boolean, DateTime, Enum, ForeignKey, String, Text, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.organizers.enums import EventRole, MembershipStatus, OrganizerRole, OrgStatus

role_enum = Enum(OrganizerRole, native_enum=False, create_constraint=True, name="organizer_role")
event_role_enum = Enum(EventRole, native_enum=False, create_constraint=True, name="event_role")


class Organizer(Base):
    __tablename__ = "organizers"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(String(200))
    slug: Mapped[str] = mapped_column(String(160), unique=True)
    description: Mapped[str | None] = mapped_column(Text)
    logo_url: Mapped[str | None] = mapped_column(String(500))
    status: Mapped[OrgStatus] = mapped_column(
        Enum(OrgStatus, native_enum=False, create_constraint=True, name="org_status"),
        default=OrgStatus.ACTIVE,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class OrganizerMembership(Base):
    __tablename__ = "organizer_memberships"
    __table_args__ = (UniqueConstraint("organizer_id", "user_id"),)

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    organizer_id: Mapped[UUID] = mapped_column(
        ForeignKey("organizers.id", ondelete="CASCADE"), index=True
    )
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    role: Mapped[OrganizerRole] = mapped_column(role_enum)
    status: Mapped[MembershipStatus] = mapped_column(
        Enum(MembershipStatus, native_enum=False, create_constraint=True, name="membership_status")
    )
    since: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class EventStaff(Base):
    """Single-event access for helpers who are not part of the organizer team."""

    __tablename__ = "event_staff"
    __table_args__ = (UniqueConstraint("event_id", "user_id", name="uq_event_staff_event_user"),)

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    event_id: Mapped[UUID] = mapped_column(ForeignKey("events.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    role: Mapped[EventRole] = mapped_column(event_role_enum)
    role_label: Mapped[str | None] = mapped_column(String(100), nullable=True)
    checked_in_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    from_organizer_membership: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        server_default=text("false"),
        nullable=False,
    )
    since: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class OrganizerInvitation(Base):
    __tablename__ = "organizer_invitations"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    organizer_id: Mapped[UUID] = mapped_column(
        ForeignKey("organizers.id", ondelete="CASCADE"), index=True
    )
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    role: Mapped[OrganizerRole] = mapped_column(role_enum)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
