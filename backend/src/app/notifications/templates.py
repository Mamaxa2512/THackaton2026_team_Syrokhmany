"""Locale-aware rendering of the registration confirmation and the day digest."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime
from html import escape
from typing import Self
from zoneinfo import ZoneInfo

from app.agenda.schemas import AgendaItemRead
from app.core.enums import Language
from app.core.i18n import format_date, normalize_locale, resolve_timezone
from app.events.schemas import EventSummary
from app.users.schemas import UserRead


@dataclass(frozen=True)
class EmailRecipient:
    """The fields a template and the transport need from a user."""

    email: str
    name: str | None
    locale: Language
    timezone: str

    @classmethod
    def from_user(cls, user: UserRead) -> Self:
        """Map the user fields a template needs, without leaking the ORM model."""
        return cls(
            email=user.email,
            name=user.name,
            locale=user.locale,
            timezone=user.timezone,
        )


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
        "reminder_subject": "Reminder: {title}",
        "reminder_intro": "{title} starts at {time}.",
        "change_subject": "Schedule change: {title}",
        "change_intro": "{title} was updated. New details:",
        "push_reminder_title": "Reminder: {title}",
        "push_reminder_body": "{title} starts at {time}.",
        "push_change_title": "Schedule change: {title}",
        "push_change_body": "Updated: {range}",
        "announcement_subject": "Update from {event}: {title}",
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
        "reminder_subject": "Pripomienka: {title}",
        "reminder_intro": "{title} sa začína o {time}.",
        "change_subject": "Zmena programu: {title}",
        "change_intro": "{title} bol aktualizovaný. Nové detaily:",
        "push_reminder_title": "Pripomienka: {title}",
        "push_reminder_body": "{title} sa začína o {time}.",
        "push_change_title": "Zmena programu: {title}",
        "push_change_body": "Aktualizované: {range}",
        "announcement_subject": "Aktualita z podujatia {event}: {title}",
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
        "reminder_subject": "Напоминание: {title}",
        "reminder_intro": "{title} начинается в {time}.",
        "change_subject": "Изменение программы: {title}",
        "change_intro": "{title} обновлён. Новые детали:",
        "push_reminder_title": "Напоминание: {title}",
        "push_reminder_body": "{title} начинается в {time}.",
        "push_change_title": "Изменение программы: {title}",
        "push_change_body": "Обновлено: {range}",
        "announcement_subject": "Новости мероприятия {event}: {title}",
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


def _item_slot(item: AgendaItemRead) -> DigestSlot:
    return DigestSlot(
        title=item.title,
        start_at=item.time_slot.start_at,
        end_at=item.time_slot.end_at,
        room=item.room.name if item.room is not None else None,
        track=item.track.name if item.track is not None else None,
    )


def _render_zone(
    recipient: EmailRecipient,
    event: EventSummary,
    item: AgendaItemRead,
) -> ZoneInfo:
    return resolve_timezone(recipient.timezone or item.time_slot.timezone or event.timezone)


def _when_label(label: str, event: EventSummary, item: AgendaItemRead) -> str:
    """Render a time in the recipient's zone with the event zone as context."""
    details = _slot_details(_item_slot(item))
    when = f"{label} ({event.timezone})"
    return f"{when} — {details}" if details else when


def _render_slot_email(
    recipient: EmailRecipient,
    event: EventSummary,
    item: AgendaItemRead,
    *,
    app_url: str,
    subject_key: str,
    intro_key: str,
    label: str,
    intro_values: dict[str, str],
) -> EmailContent:
    locale = normalize_locale(recipient.locale)
    name = _display_name(recipient)
    url = _event_url(app_url, event.slug)
    subject = _t(locale, subject_key).format(**intro_values, title=item.title)
    intro = _t(locale, intro_key).format(**intro_values, title=item.title)
    when = _when_label(label, event, item)
    when_label = _t(locale, "when")
    open_event = _t(locale, "open_event")

    lines = [
        _t(locale, "greeting").format(name=name),
        "",
        intro,
        f"{when_label}: {when}",
        "",
        f"{open_event}: {url}",
    ]
    html_body = _document_html(
        title=item.title,
        body=_paragraphs_html(
            [
                escape(_t(locale, "greeting").format(name=name)),
                escape(intro),
                f"{escape(when_label)}: {escape(when)}",
                f'<a href="{escape(url, quote=True)}">{escape(open_event)}</a>',
            ]
        ),
        footer=_t(locale, "footer"),
    )
    return EmailContent(subject=subject, text_body="\n".join(lines), html_body=html_body)


def render_slot_reminder(
    recipient: EmailRecipient,
    event: EventSummary,
    item: AgendaItemRead,
    *,
    app_url: str,
) -> EmailContent:
    """Render the reminder for one selected slot in the recipient's locale."""
    timezone = _render_zone(recipient, event, item)
    time_label = format_time(item.time_slot.start_at, timezone)
    return _render_slot_email(
        recipient,
        event,
        item,
        app_url=app_url,
        subject_key="reminder_subject",
        intro_key="reminder_intro",
        label=time_label,
        intro_values={"time": time_label},
    )


def render_schedule_change(
    recipient: EmailRecipient,
    event: EventSummary,
    item: AgendaItemRead,
    *,
    app_url: str,
) -> EmailContent:
    """Render the change notice for one selected slot."""
    timezone = _render_zone(recipient, event, item)
    range_label = format_range(
        item.time_slot.start_at,
        item.time_slot.end_at,
        timezone,
    )
    return _render_slot_email(
        recipient,
        event,
        item,
        app_url=app_url,
        subject_key="change_subject",
        intro_key="change_intro",
        label=range_label,
        intro_values={"range": range_label},
    )


def render_slot_reminder_push(
    recipient: EmailRecipient,
    event: EventSummary,
    item: AgendaItemRead,
) -> tuple[str, str]:
    """Return the short push title and body for a slot reminder."""
    locale = normalize_locale(recipient.locale)
    timezone = _render_zone(recipient, event, item)
    time_label = format_time(item.time_slot.start_at, timezone)
    return (
        _t(locale, "push_reminder_title").format(title=item.title),
        _t(locale, "push_reminder_body").format(title=item.title, time=time_label),
    )


def render_schedule_change_push(
    recipient: EmailRecipient,
    event: EventSummary,
    item: AgendaItemRead,
) -> tuple[str, str]:
    """Return the short push title and body for a schedule change."""
    locale = normalize_locale(recipient.locale)
    timezone = _render_zone(recipient, event, item)
    range_label = format_range(
        item.time_slot.start_at,
        item.time_slot.end_at,
        timezone,
    )
    return (
        _t(locale, "push_change_title").format(title=item.title),
        _t(locale, "push_change_body").format(title=item.title, range=range_label),
    )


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


def render_announcement(
    recipient: EmailRecipient,
    event: EventSummary,
    *,
    title: str,
    body: str,
    app_url: str,
) -> EmailContent:
    """Render one organizer broadcast for a recipient in their locale."""
    locale = normalize_locale(recipient.locale)
    name = _display_name(recipient)
    url = _event_url(app_url, event.slug)
    open_event = _t(locale, "open_event")

    subject = _t(locale, "announcement_subject").format(event=event.title, title=title)
    lines = [
        _t(locale, "greeting").format(name=name),
        "",
        body,
        "",
        f"{open_event}: {url}",
    ]
    html_body = _document_html(
        title,
        _paragraphs_html(
            [
                escape(_t(locale, "greeting").format(name=name)),
                escape(body).replace("\n", "<br>"),
                f'<a href="{escape(url, quote=True)}">{escape(open_event)}</a>',
            ]
        ),
        footer=_t(locale, "footer"),
    )
    return EmailContent(subject=subject, text_body="\n".join(lines), html_body=html_body)
