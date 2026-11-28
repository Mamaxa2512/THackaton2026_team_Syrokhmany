"""Enums of the event catalog."""

from enum import StrEnum


class EventType(StrEnum):
    CONFERENCE = "CONFERENCE"
    HACKATHON = "HACKATHON"
    WORKSHOP = "WORKSHOP"
    GAMEJAM = "GAMEJAM"
    MEETUP = "MEETUP"
    OTHER = "OTHER"


class EventStatus(StrEnum):
    DRAFT = "DRAFT"
    PUBLISHED = "PUBLISHED"
    CANCELLED = "CANCELLED"


class EventVisibility(StrEnum):
    PRIVATE = "PRIVATE"
    UNLISTED = "UNLISTED"
    PUBLIC = "PUBLIC"


class PerkCategory(StrEnum):
    MERCH = "MERCH"
    DRINK = "DRINK"
    FOOD = "FOOD"
    SERVICE = "SERVICE"
    OTHER = "OTHER"
