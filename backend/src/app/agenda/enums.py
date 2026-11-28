"""Enums of the event program."""

from enum import StrEnum


class AgendaItemType(StrEnum):
    MAIN_PROGRAM = "MAIN_PROGRAM"
    SESSION = "SESSION"
    BREAK = "BREAK"
    LOGISTICS = "LOGISTICS"
    NETWORKING = "NETWORKING"


class SessionFormat(StrEnum):
    TALK = "TALK"
    WORKSHOP = "WORKSHOP"
    PANEL = "PANEL"
    ROUNDTABLE = "ROUNDTABLE"
    COMPETITION = "COMPETITION"
    OTHER = "OTHER"


class SessionStatus(StrEnum):
    DRAFT = "DRAFT"
    SCHEDULED = "SCHEDULED"
    LIVE = "LIVE"
    FINISHED = "FINISHED"
    CANCELLED = "CANCELLED"


class SpeakerRole(StrEnum):
    SPEAKER = "SPEAKER"
    MODERATOR = "MODERATOR"
    HOST = "HOST"
