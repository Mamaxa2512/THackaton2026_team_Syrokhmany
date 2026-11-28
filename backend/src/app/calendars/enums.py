"""Enumerations for calendar connections and their sync state."""

from enum import StrEnum


class CalendarProviderName(StrEnum):
    GOOGLE = "GOOGLE"
    MICROSOFT = "MICROSOFT"


class CalendarConnectionStatus(StrEnum):
    ACTIVE = "ACTIVE"
    REAUTH_REQUIRED = "REAUTH_REQUIRED"
    REVOKED = "REVOKED"
    ERROR = "ERROR"


class CalendarLinkState(StrEnum):
    SYNCED = "SYNCED"
    MISSING_EXTERNALLY = "MISSING_EXTERNALLY"
    ERROR = "ERROR"


class CalendarSyncJobStatus(StrEnum):
    PENDING = "PENDING"
    RUNNING = "RUNNING"
    DONE = "DONE"
    FAILED = "FAILED"
