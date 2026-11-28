"""Domain errors for calendar connections."""

from app.core.errors import AppError, NotFound, Validation


class CalendarConnectionNotFound(NotFound):
    code = "calendar_connection_not_found"


class InvalidOAuthState(Validation):
    code = "invalid_oauth_state"


class CalendarProviderUnavailable(AppError):
    status_code = 503
    code = "calendar_provider_unavailable"


class CalendarConnectionNotActive(AppError):
    status_code = 409
    code = "calendar_connection_not_active"
