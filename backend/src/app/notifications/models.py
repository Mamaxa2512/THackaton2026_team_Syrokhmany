"""SQLAlchemy models: `ScheduledNotification`."""

from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Index,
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
    BroadcastDeliveryStatus,
    DeliveryChannel,
    EventUpdateAudience,
    EventUpdateChannel,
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


class EventUpdate(Base):
    """An announcement shown in an event's public updates feed."""

    __tablename__ = "event_updates"
    __table_args__ = (
        CheckConstraint(
            "length(body) BETWEEN 1 AND 2000",
            name="ck_event_updates_body_length",
        ),
        CheckConstraint(
            "audience IN ('ALL_REGISTERED', 'SESSION_PLANS')",
            name="ck_event_updates_audience",
        ),
        CheckConstraint(
            "channel = 'ANNOUNCEMENT'",
            name="ck_event_updates_channel",
        ),
        Index("ix_event_updates_event_created", "event_id", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    event_id: Mapped[UUID] = mapped_column(
        ForeignKey("events.id", ondelete="CASCADE"),
        index=True,
    )
    sender_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    audience: Mapped[EventUpdateAudience] = mapped_column(
        Enum(
            EventUpdateAudience,
            name="event_update_audience",
            native_enum=False,
            create_constraint=False,
            length=24,
            values_callable=lambda enum: [item.value for item in enum],
        ),
    )
    channel: Mapped[EventUpdateChannel] = mapped_column(
        Enum(
            EventUpdateChannel,
            name="event_update_channel",
            native_enum=False,
            create_constraint=False,
            length=16,
            values_callable=lambda enum: [item.value for item in enum],
        ),
        default=EventUpdateChannel.ANNOUNCEMENT,
        server_default=EventUpdateChannel.ANNOUNCEMENT.value,
    )
    title: Mapped[str] = mapped_column(String(200))
    body: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        server_default=func.now(),
    )


class EventUpdatePreference(Base):
    """Per-user notification preferences for one event."""

    __tablename__ = "event_update_preferences"
    __table_args__ = (
        UniqueConstraint(
            "event_id",
            "user_id",
            name="uq_event_update_preferences_event_user",
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    event_id: Mapped[UUID] = mapped_column(
        ForeignKey("events.id", ondelete="CASCADE"),
        index=True,
    )
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
    )
    schedule_changes: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        server_default="true",
    )
    reminders: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true")
    announcements: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        server_default="true",
    )
    partners_offers: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        server_default="false",
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        onupdate=func.now(),
        server_default=func.now(),
    )


class EventBroadcastDelivery(Base):
    """A queued email or push delivery for one event update and recipient."""

    __tablename__ = "event_broadcast_deliveries"
    __table_args__ = (
        UniqueConstraint(
            "event_update_id",
            "user_id",
            "channel",
            name="uq_event_broadcast_deliveries_update_user_channel",
        ),
        CheckConstraint(
            "channel IN ('EMAIL', 'PUSH')",
            name="ck_event_broadcast_deliveries_channel",
        ),
        CheckConstraint(
            "status IN ('QUEUED', 'SENT', 'FAILED', 'CANCELLED')",
            name="ck_event_broadcast_deliveries_status",
        ),
        Index("ix_event_broadcast_deliveries_due", "status", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    event_update_id: Mapped[UUID] = mapped_column(
        ForeignKey("event_updates.id", ondelete="CASCADE"),
    )
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
    )
    channel: Mapped[DeliveryChannel] = mapped_column(
        Enum(
            DeliveryChannel,
            name="delivery_channel",
            values_callable=lambda enum: [item.value for item in enum],
        ),
    )
    status: Mapped[BroadcastDeliveryStatus] = mapped_column(
        Enum(
            BroadcastDeliveryStatus,
            name="broadcast_delivery_status",
            native_enum=False,
            create_constraint=False,
            length=16,
            values_callable=lambda enum: [item.value for item in enum],
        ),
        default=BroadcastDeliveryStatus.QUEUED,
        server_default=BroadcastDeliveryStatus.QUEUED.value,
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
