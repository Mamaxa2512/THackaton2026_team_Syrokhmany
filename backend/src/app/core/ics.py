"""RFC 5545 calendar serialization shared by event and plan exports."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime

_PROD_ID = "-//Event Experience//EN"
_LINE_LIMIT = 75


@dataclass(frozen=True)
class CalendarEvent:
    """One VEVENT. All datetimes must be timezone-aware."""

    uid: str
    summary: str
    start_at: datetime
    end_at: datetime
    description: str = ""
    location: str = ""
    url: str = ""


def _utc_stamp(value: datetime) -> str:
    if value.tzinfo is None:
        raise ValueError("calendar datetimes must be timezone-aware")
    return value.astimezone(UTC).strftime("%Y%m%dT%H%M%SZ")


def _escape_text(value: str) -> str:
    return (
        value.replace("\\", "\\\\")
        .replace("\r\n", "\n")
        .replace("\n", "\\n")
        .replace(";", "\\;")
        .replace(",", "\\,")
    )


def _fold(line: str) -> str:
    """Fold a content line to at most 75 UTF-8 octets per physical line."""
    if len(line.encode("utf-8")) <= _LINE_LIMIT:
        return line

    chunks: list[str] = []
    current = ""
    for char in line:
        candidate = current + char
        if len(candidate.encode("utf-8")) > _LINE_LIMIT:
            chunks.append(current)
            current = " " + char
        else:
            current = candidate
    chunks.append(current)
    return "\r\n".join(chunks)


def build_calendar(
    events: Sequence[CalendarEvent],
    *,
    calendar_name: str,
    now: datetime | None = None,
) -> bytes:
    """Build a VCALENDAR document with UTC timestamps.

    UTC is used on purpose: every calendar app resolves it to the viewer's
    local timezone, so the same file is correct regardless of device settings.
    """
    stamp = _utc_stamp(now or datetime.now(UTC))
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        f"PRODID:{_PROD_ID}",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        f"X-WR-CALNAME:{_escape_text(calendar_name)}",
    ]

    for event in events:
        lines.extend(
            [
                "BEGIN:VEVENT",
                f"UID:{event.uid}",
                f"DTSTAMP:{stamp}",
                f"DTSTART:{_utc_stamp(event.start_at)}",
                f"DTEND:{_utc_stamp(event.end_at)}",
                f"SUMMARY:{_escape_text(event.summary)}",
            ]
        )
        if event.description:
            lines.append(f"DESCRIPTION:{_escape_text(event.description)}")
        if event.location:
            lines.append(f"LOCATION:{_escape_text(event.location)}")
        if event.url:
            lines.append(f"URL:{event.url}")
        lines.extend(["STATUS:CONFIRMED", "END:VEVENT"])

    lines.append("END:VCALENDAR")
    document = "\r\n".join(_fold(line) for line in lines) + "\r\n"
    return document.encode("utf-8")
