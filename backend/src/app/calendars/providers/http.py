"""HTTP helpers shared by the provider adapters."""

from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from typing import Any

import httpx

from app.calendars.providers.base import CalendarProviderError, ProviderErrorKind

_MAX_RETRY_AFTER_SECONDS = 24 * 60 * 60


def _retry_after(response: httpx.Response) -> int | None:
    value = response.headers.get("retry-after")
    if not value:
        return None
    if value.isdigit():
        return min(int(value), _MAX_RETRY_AFTER_SECONDS)
    try:
        parsed = parsedate_to_datetime(value)
    except TypeError, ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    delay = int((parsed - datetime.now(UTC)).total_seconds())
    return max(0, min(delay, _MAX_RETRY_AFTER_SECONDS))


def _kind_for_status(status_code: int) -> ProviderErrorKind:
    if status_code == 401:
        return ProviderErrorKind.UNAUTHORIZED
    if status_code == 403:
        return ProviderErrorKind.FORBIDDEN
    if status_code in (404, 410):
        return ProviderErrorKind.NOT_FOUND
    if status_code == 409:
        return ProviderErrorKind.CONFLICT
    if status_code == 429:
        return ProviderErrorKind.RATE_LIMITED
    if status_code >= 500:
        return ProviderErrorKind.SERVER_ERROR
    return ProviderErrorKind.INVALID_REQUEST


def raise_for_provider_error(response: httpx.Response) -> None:
    """Map a failed provider response to the internal error type.

    The response body is never included: it may contain provider detail or
    echoed tokens.
    """
    if response.is_success:
        return
    raise CalendarProviderError(
        _kind_for_status(response.status_code),
        status_code=response.status_code,
        retry_after_seconds=_retry_after(response),
    )


def raise_for_oauth_error(response: httpx.Response) -> None:
    """Map a failed token/revoke call, distinguishing `invalid_grant`."""
    if response.is_success:
        return
    payload: dict[str, Any] = {}
    try:
        parsed = response.json()
        if isinstance(parsed, dict):
            payload = parsed
    except ValueError:
        pass
    error = payload.get("error")
    kind = (
        ProviderErrorKind.INVALID_GRANT
        if error == "invalid_grant"
        else _kind_for_status(response.status_code)
    )
    raise CalendarProviderError(
        kind,
        status_code=response.status_code,
        retry_after_seconds=_retry_after(response),
    )
