"""Locale-aware rendering of the registration confirmation and the day digest."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime
from html import escape
from zoneinfo import ZoneInfo

from app.core.enums import Language
from app.core.i18n import format_date, normalize_locale, resolve_timezone
from app.events.schemas import EventSummary


@dataclass(frozen=True)
class EmailRecipient:
    """The fields a template and the transport need from a user."""

    email: str
    name: str | None
    locale: Language
    timezone: str


@dataclass(frozen=True)
class EmailContent:
    subject: str
    text_body: str
    html_body: str


@dataclass(frozen=True)
class DigestSlot:
    title: str
    start_at: datetime
    end_at: datetime
    room: str | None = None
    track: str | None = None


_STRINGS: dict[Language, dict[str, str]] = {
    Language.EN: {
        "greeting": "Hi {name},",
        "registration_subject": "You're registered for {event}",
        "registration_intro": "You're registered for {event}.",
        "when": "When",
        "where": "Where",
        "calendar_attached": "The event calendar is attached.",
        "open_event": "Open the event",
        "digest_subject": "Your plan for {event} — {date}",
        "digest_intro": "Here is your plan for {date} (event time: {event_timezone}).",
        "digest_times": "Times are shown in {timezone}.",
        "digest_attached": "The .ics file with your selected slots is attached.",
        "digest_no_slots": "You have no selected slots for this day.",
        "footer": "Digital Event Experience",
    },
    Language.SK: {
        "greeting": "Dobrý deň, {name},",
        "registration_subject": "Ste zaregistrovaní na {event}",
        "registration_intro": "Ste zaregistrovaní na {event}.",
        "when": "Kedy",
        "where": "Kde",
        "calendar_attached": "Kalendár podujatia je v prílohe.",
        "open_event": "Otvoriť podujatie",
        "digest_subject": "Váš plán na {event} — {date}",
        "digest_intro": "Tu je váš plán na {date} (čas podujatia: {event_timezone}).",
        "digest_times": "Časy sú zobrazené v pásme {timezone}.",
        "digest_attached": "Súbor .ics s vybranými blokmi je v prílohe.",
        "digest_no_slots": "Na tento deň nemáte vybrané žiadne bloky.",
        "footer": "Digital Event Experience",
    },
    Language.RU: {
        "greeting": "Здравствуйте, {name}!",
        "registration_subject": "Вы зарегистрированы на {event}",
        "registration_intro": "Вы зарегистрированы на {event}.",
        "when": "Когда",
        "where": "Где",
        "calendar_attached": "Календарь мероприятия приложен.",
        "open_event": "Открыть мероприятие",
        "digest_subject": "Ваш план на {event} — {date}",
        "digest_intro": "Ваш план на {date} (время мероприятия: {event_timezone}).",
        "digest_times": "Время указано в часовом поясе {timezone}.",
        "digest_attached": "Файл .ics с выбранными слотами приложен.",
        "digest_no_slots": "На этот день у вас нет выбранных слотов.",
        "footer": "Digital Event Experience",
    },
}


def _t(locale: Language, key: str) -> str:
    return _STRINGS[normalize_locale(locale)][key]


def format_time(value: datetime, timezone: ZoneInfo) -> str:
    return value.astimezone(timezone).strftime("%H:%M")


def format_range(start_at: datetime, end_at: datetime, timezone: ZoneInfo) -> str:
    return f"{format_time(start_at, timezone)}–{format_time(end_at, timezone)}"


def _display_name(recipient: EmailRecipient) -> str:
    if recipient.name is not None and recipient.name.strip():
        return recipient.name.strip()
    return recipient.email.split("@", 1)[0]


def _paragraphs_html(paragraphs: Sequence[str]) -> str:
    return "".join(f"<p>{paragraph}</p>" for paragraph in paragraphs)


def _document_html(title: str, body: str, *, footer: str) -> str:
    return (
        "<!doctype html>"
        '<html><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1"></head>'
        '<body style="font-family:system-ui,sans-serif;line-height:1.5">'
        f"<h1>{escape(title)}</h1>"
        f"{body}"
        f'<p style="color:#666">{escape(footer)}</p>'
        "</body></html>"
    )


def _slot_details(slot: DigestSlot) -> str:
    return " · ".join(part for part in (slot.room, slot.track) if part)


def _slot_line(slot: DigestSlot, timezone: ZoneInfo) -> str:
    details = _slot_details(slot)
    prefix = format_range(slot.start_at, slot.end_at, timezone)
    suffix = f" — {details}" if details else ""
    return f"{prefix} · {slot.title}{suffix}"


def _event_url(app_url: str, slug: str) -> str:
    return f"{app_url.rstrip('/')}/events/{slug}"


def render_registration_confirmation(
    recipient: EmailRecipient,
    event: EventSummary,
    *,
    app_url: str,
) -> EmailContent:
    locale = normalize_locale(recipient.locale)
    timezone = resolve_timezone(recipient.timezone)
    name = _display_name(recipient)
    url = _event_url(app_url, event.slug)

    event_date = format_date(event.start_at.astimezone(timezone).date(), locale)
    when = (
        f"{event_date}, {format_range(event.start_at, event.end_at, timezone)} "
        f"({recipient.timezone or 'UTC'})"
    )
    venue = ""
    if event.venue is not None:
        venue = event.venue.name
        if event.venue.address:
            venue = f"{venue}, {event.venue.address}"

    subject = _t(locale, "registration_subject").format(event=event.title)
    lines = [
        _t(locale, "greeting").format(name=name),
        "",
        _t(locale, "registration_intro").format(event=event.title),
        f"{_t(locale, 'when')}: {when}",
    ]
    if venue:
        lines.append(f"{_t(locale, 'where')}: {venue}")
    lines.extend(
        [
            "",
            _t(locale, "calendar_attached"),
            f"{_t(locale, 'open_event')}: {url}",
        ]
    )

    html_body = _document_html(
        event.title,
        _paragraphs_html(
            [
                escape(_t(locale, "greeting").format(name=name)),
                escape(_t(locale, "registration_intro").format(event=event.title)),
                f"{escape(_t(locale, 'when'))}: {escape(when)}",
                *([f"{escape(_t(locale, 'where'))}: {escape(venue)}"] if venue else []),
                escape(_t(locale, "calendar_attached")),
                f'<a href="{escape(url, quote=True)}">{escape(_t(locale, "open_event"))}</a>',
            ]
        ),
        footer=_t(locale, "footer"),
    )
    return EmailContent(subject=subject, text_body="\n".join(lines), html_body=html_body)


def render_day_digest(
    recipient: EmailRecipient,
    event: EventSummary,
    day: date,
    slots: Sequence[DigestSlot],
    *,
    app_url: str,
) -> EmailContent:
    locale = normalize_locale(recipient.locale)
    timezone = resolve_timezone(recipient.timezone)
    name = _display_name(recipient)
    url = _event_url(app_url, event.slug)
    date_label = format_date(day, locale)

    subject = _t(locale, "digest_subject").format(event=event.title, date=date_label)
    intro = _t(locale, "digest_intro").format(
        date=date_label,
        event_timezone=event.timezone,
    )
    lines = [
        _t(locale, "greeting").format(name=name),
        "",
        intro,
        "",
    ]
    if slots:
        lines.extend(f"- {_slot_line(slot, timezone)}" for slot in slots)
    else:
        lines.append(_t(locale, "digest_no_slots"))
    lines.extend(
        [
            "",
            _t(locale, "digest_times").format(timezone=recipient.timezone or "UTC"),
            _t(locale, "digest_attached"),
            f"{_t(locale, 'open_event')}: {url}",
        ]
    )

    if slots:
        items = "".join(
            f"<li><strong>{escape(format_range(slot.start_at, slot.end_at, timezone))}</strong>"
            f" — {escape(slot.title)}"
            + (
                f' <span style="color:#666">{escape(_slot_details(slot))}</span>'
                if slot.room or slot.track
                else ""
            )
            + "</li>"
            for slot in slots
        )
        list_html = f"<ul>{items}</ul>"
    else:
        list_html = f"<p>{escape(_t(locale, 'digest_no_slots'))}</p>"

    html_body = _document_html(
        event.title,
        _paragraphs_html(
            [
                escape(_t(locale, "greeting").format(name=name)),
                escape(intro),
            ]
        )
        + list_html
        + _paragraphs_html(
            [
                escape(_t(locale, "digest_times").format(timezone=recipient.timezone or "UTC")),
                escape(_t(locale, "digest_attached")),
                f'<a href="{escape(url, quote=True)}">{escape(_t(locale, "open_event"))}</a>',
            ]
        ),
        footer=_t(locale, "footer"),
    )
    return EmailContent(subject=subject, text_body="\n".join(lines), html_body=html_body)
