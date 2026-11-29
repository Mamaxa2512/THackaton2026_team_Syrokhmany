"""SQLAlchemy models: `ScheduledNotification` and `EventAnnouncement`."""

from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import (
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
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.notifications.enums import (
    AnnouncementAudience,
    DeliveryChannel,
    NotificationStatus,
    NotificationType,
)


class ScheduledNotification(Base):
    """A notification queued for one user. `dedupe_key` makes retries safe."""

    __tablename__ = "scheduled_notifications"
    __table_args__ = (
        UniqueConstraint("dedupe_key", name="uq_scheduled_notifications_dedupe_key"),
        Index("ix_scheduled_notifications_due", "status", "send_at"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
    )
    event_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("events.id", ondelete="CASCADE"),
        index=True,
        nullable=True,
    )
    agenda_item_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("agenda_items.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    type: Mapped[NotificationType] = mapped_column(
        Enum(
            NotificationType,
            name="notification_type",
            values_callable=lambda enum: [item.value for item in enum],
        ),
    )
    dedupe_key: Mapped[str] = mapped_column(String(255))
    params: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        default=dict,
        server_default=text("'{}'::jsonb"),
    )
    send_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    status: Mapped[NotificationStatus] = mapped_column(
        Enum(
            NotificationStatus,
            name="notification_status",
            values_callable=lambda enum: [item.value for item in enum],
        ),
        default=NotificationStatus.SCHEDULED,
        server_default=NotificationStatus.SCHEDULED.value,
    )
    channel: Mapped[DeliveryChannel] = mapped_column(
        Enum(
            DeliveryChannel,
            name="delivery_channel",
            values_callable=lambda enum: [item.value for item in enum],
        ),
        default=DeliveryChannel.EMAIL,
        server_default=DeliveryChannel.EMAIL.value,
    )
    sent_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        server_default=func.now(),
    )


class EventAnnouncement(Base):
    """One organizer broadcast and its place in the attendee updates feed."""

    __tablename__ = "event_announcements"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    event_id: Mapped[UUID] = mapped_column(
        ForeignKey("events.id", ondelete="CASCADE"),
        index=True,
    )
    created_by_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        index=True,
    )
    title: Mapped[str] = mapped_column(String(200))
    body: Mapped[str] = mapped_column(Text)
    audience: Mapped[AnnouncementAudience] = mapped_column(
        Enum(
            AnnouncementAudience,
            native_enum=False,
            create_constraint=True,
            name="announcement_audience",
        ),
    )
    recipient_count: Mapped[int] = mapped_column(Integer)
    sent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        server_default=func.now(),
    )
