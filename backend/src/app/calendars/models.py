"""SQLAlchemy models for direct calendar integration.

Three aggregates live here:

* `CalendarConnection` — one OAuth link to a provider account.
* `CalendarEventLink` — the mapping between a plan item and its external event.
* `CalendarSyncJob` — a reconcile work item.

`CalendarOAuthState` is a short-lived PKCE/state record. It is stored
server-side so a replayed or mismatched callback is rejected.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.calendars.enums import (
    CalendarConnectionStatus,
    CalendarLinkState,
    CalendarProviderName,
    CalendarSyncJobStatus,
)
from app.db.base import Base

if TYPE_CHECKING:
    from app.users.models import User


PROVIDER_ENUM = Enum(
    CalendarProviderName,
    name="calendar_provider",
    values_callable=lambda enum: [item.value for item in enum],
)


class CalendarConnection(Base):
    """An attendee's OAuth connection to one external calendar account."""

    __tablename__ = "calendar_connections"
    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "provider",
            "provider_account_id",
            name="uq_calendar_connections_user_provider_account",
        ),
        Index("ix_calendar_connections_sync", "status", "sync_enabled", "last_synced_at"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
    )
    provider: Mapped[CalendarProviderName] = mapped_column(PROVIDER_ENUM, nullable=False)
    provider_account_id: Mapped[str] = mapped_column(String(320), nullable=False)
    external_calendar_id: Mapped[str | None] = mapped_column(String(512))
    access_token_enc: Mapped[str | None] = mapped_column(Text)
    refresh_token_enc: Mapped[str | None] = mapped_column(Text)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    scopes: Mapped[list[str]] = mapped_column(
        ARRAY(String(255)),
        default=list,
        server_default=text("'{}'::varchar[]"),
        nullable=False,
    )
    status: Mapped[CalendarConnectionStatus] = mapped_column(
        Enum(
            CalendarConnectionStatus,
            name="calendar_connection_status",
            values_callable=lambda enum: [item.value for item in enum],
        ),
        default=CalendarConnectionStatus.ACTIVE,
        server_default=CalendarConnectionStatus.ACTIVE.value,
        nullable=False,
    )
    sync_enabled: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        server_default=text("true"),
        nullable=False,
    )
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        server_default=func.now(),
        nullable=False,
    )
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    user: Mapped[User] = relationship("User", lazy="raise")
    links: Mapped[list[CalendarEventLink]] = relationship(
        back_populates="connection",
        cascade="all, delete-orphan",
        lazy="raise",
    )
    jobs: Mapped[list[CalendarSyncJob]] = relationship(
        back_populates="connection",
        cascade="all, delete-orphan",
        lazy="raise",
    )


class CalendarEventLink(Base):
    """The external event created for one agenda item in one connection."""

    __tablename__ = "calendar_event_links"
    __table_args__ = (
        UniqueConstraint(
            "connection_id",
            "agenda_item_id",
            name="uq_calendar_event_links_connection_item",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    connection_id: Mapped[UUID] = mapped_column(
        ForeignKey("calendar_connections.id", ondelete="CASCADE"),
        index=True,
    )
    agenda_item_id: Mapped[UUID] = mapped_column(
        ForeignKey("agenda_items.id", ondelete="CASCADE"),
        index=True,
    )
    external_event_id: Mapped[str | None] = mapped_column(String(512))
    ical_uid: Mapped[str] = mapped_column(String(255), nullable=False)
    etag_or_change_key: Mapped[str | None] = mapped_column(String(512))
    sync_state: Mapped[CalendarLinkState] = mapped_column(
        Enum(
            CalendarLinkState,
            name="calendar_link_state",
            values_callable=lambda enum: [item.value for item in enum],
        ),
        default=CalendarLinkState.SYNCED,
        server_default=CalendarLinkState.SYNCED.value,
        nullable=False,
    )
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    connection: Mapped[CalendarConnection] = relationship(
        back_populates="links",
        lazy="raise",
    )


class CalendarSyncJob(Base):
    """A reconcile request. Workers claim rows with `FOR UPDATE SKIP LOCKED`."""

    __tablename__ = "calendar_sync_jobs"
    __table_args__ = (Index("ix_calendar_sync_jobs_due", "status", "run_after"),)

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    connection_id: Mapped[UUID] = mapped_column(
        ForeignKey("calendar_connections.id", ondelete="CASCADE"),
        index=True,
    )
    status: Mapped[CalendarSyncJobStatus] = mapped_column(
        Enum(
            CalendarSyncJobStatus,
            name="calendar_sync_job_status",
            values_callable=lambda enum: [item.value for item in enum],
        ),
        default=CalendarSyncJobStatus.PENDING,
        server_default=CalendarSyncJobStatus.PENDING.value,
        nullable=False,
    )
    attempts: Mapped[int] = mapped_column(
        Integer,
        default=0,
        server_default="0",
        nullable=False,
    )
    run_after: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    last_error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    connection: Mapped[CalendarConnection] = relationship(
        back_populates="jobs",
        lazy="raise",
    )


class CalendarOAuthState(Base):
    """A single-use OAuth state value with its PKCE verifier."""

    __tablename__ = "calendar_oauth_states"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
    )
    provider: Mapped[CalendarProviderName] = mapped_column(PROVIDER_ENUM, nullable=False)
    state_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    code_verifier_enc: Mapped[str] = mapped_column(Text, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
