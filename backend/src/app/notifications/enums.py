"""Enums of the notification domain."""

from enum import StrEnum


class NotificationType(StrEnum):
    SLOT_REMINDER = "SLOT_REMINDER"
    PLAN_DIGEST = "PLAN_DIGEST"
    SCHEDULE_CHANGE = "SCHEDULE_CHANGE"
    REGISTRATION_CONFIRMED = "REGISTRATION_CONFIRMED"
    EVENT_REMINDER = "EVENT_REMINDER"
    TASK_ASSIGNED = "TASK_ASSIGNED"
    TASK_DUE = "TASK_DUE"
    EVENT_CANCELLED = "EVENT_CANCELLED"


class NotificationStatus(StrEnum):
    SCHEDULED = "SCHEDULED"
    SENT = "SENT"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


class DeliveryChannel(StrEnum):
    PUSH = "PUSH"
    EMAIL = "EMAIL"


class EventUpdateAudience(StrEnum):
    ALL_REGISTERED = "ALL_REGISTERED"
    SESSION_PLANS = "SESSION_PLANS"


class EventUpdateChannel(StrEnum):
    ANNOUNCEMENT = "ANNOUNCEMENT"


class BroadcastDeliveryStatus(StrEnum):
    QUEUED = "QUEUED"
    SENT = "SENT"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"
