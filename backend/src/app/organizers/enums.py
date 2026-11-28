from enum import StrEnum


class OrgStatus(StrEnum):
    ACTIVE = "ACTIVE"
    SUSPENDED = "SUSPENDED"


class OrganizerRole(StrEnum):
    OWNER = "OWNER"
    ADMIN = "ADMIN"
    MANAGER = "MANAGER"
    MEMBER = "MEMBER"


class MembershipStatus(StrEnum):
    INVITED = "INVITED"
    ACTIVE = "ACTIVE"
    REMOVED = "REMOVED"


class EventRole(StrEnum):
    LEAD = "LEAD"
    STAFF = "STAFF"
    VOLUNTEER = "VOLUNTEER"
    SPEAKER = "SPEAKER"
