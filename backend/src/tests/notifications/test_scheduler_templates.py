"""Locale, timezone and escaping of the plan reminder templates (#101)."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

from app.agenda.enums import AgendaItemType
from app.agenda.schemas import AgendaItemRead, TimeSlotRead
from app.core.enums import Language
from app.events.enums import EventStatus, EventType, EventVisibility
from app.events.schemas import EventSummary, VenueRead
from app.notifications.templates import (
    EmailRecipient,
    render_schedule_change,
    render_schedule_change_push,
    render_slot_reminder,
    render_slot_reminder_push,
)
from app.organizers.schemas import OrganizerSummary

START = datetime(2026, 5, 1, 9, 0, tzinfo=UTC)
APP_URL = "http://localhost:5173"


def make_event() -> EventSummary:
    return EventSummary(
        id=uuid4(),
        slug="demo",
        title="Demo Conference",
        description="A demo event",
        type=EventType.CONFERENCE,
        status=EventStatus.PUBLISHED,
        visibility=EventVisibility.PUBLIC,
        start_at=START,
        end_at=datetime(2026, 5, 1, 17, 0, tzinfo=UTC),
        timezone="Europe/Berlin",
        default_language=Language.EN,
        registration_required=True,
        organizer=OrganizerSummary(
            id=uuid4(),
            name="Telekom Events",
            slug="telekom-events",
            description=None,
            logo_url=None,
        ),
        venue=VenueRead(id=uuid4(), name="Telekom Hall", address="Bonn"),
    )


def make_recipient(
    *,
    locale: Language = Language.EN,
    timezone: str = "Europe/Berlin",
) -> EmailRecipient:
    return EmailRecipient(
        email="ada@example.com",
        name="Ada",
        locale=locale,
        timezone=timezone,
    )


def make_item(
    event: EventSummary,
    *,
    title: str = "Opening keynote",
    start_at: datetime = START,
) -> AgendaItemRead:
    return AgendaItemRead(
        id=uuid4(),
        event_id=event.id,
        title=title,
        type=AgendaItemType.MAIN_PROGRAM,
        order=0,
        time_slot=TimeSlotRead(
            start_at=start_at,
            end_at=start_at + timedelta(hours=1),
            timezone=event.timezone,
        ),
    )


def test_slot_reminder_is_translated() -> None:
    event = make_event()
    item = make_item(event)
    content = {
        locale: render_slot_reminder(
            make_recipient(locale=locale),
            event,
            item,
            app_url=APP_URL,
        )
        for locale in (Language.EN, Language.SK, Language.RU)
    }

    assert content[Language.EN].subject == "Reminder: Opening keynote"
    assert content[Language.SK].subject == "Pripomienka: Opening keynote"
    assert content[Language.RU].subject == "Напоминание: Opening keynote"
    assert "Opening keynote starts at 11:00." in content[Language.EN].text_body
    assert "Opening keynote sa začína o 11:00." in content[Language.SK].text_body
    assert "Opening keynote начинается в 11:00." in content[Language.RU].text_body


def test_schedule_change_is_translated() -> None:
    event = make_event()
    item = make_item(event)
    content = {
        locale: render_schedule_change(
            make_recipient(locale=locale),
            event,
            item,
            app_url=APP_URL,
        )
        for locale in (Language.EN, Language.SK, Language.RU)
    }

    assert content[Language.EN].subject == "Schedule change: Opening keynote"
    assert content[Language.SK].subject == "Zmena programu: Opening keynote"
    assert content[Language.RU].subject == "Изменение программы: Opening keynote"
    assert "was updated. New details:" in content[Language.EN].text_body
    assert "bol aktualizovaný. Nové detaily:" in content[Language.SK].text_body
    assert "обновлён. Новые детали:" in content[Language.RU].text_body
    assert "11:00–12:00 (Europe/Berlin)" in content[Language.EN].text_body


def test_reminder_renders_in_the_recipient_timezone_with_event_context() -> None:
    event = make_event()
    item = make_item(event)

    content = render_slot_reminder(
        make_recipient(timezone="America/New_York"),
        event,
        item,
        app_url=APP_URL,
    )

    assert "starts at 05:00." in content.text_body
    assert "(Europe/Berlin)" in content.text_body
    assert f"{APP_URL}/events/{event.slug}" in content.text_body


def test_push_templates_are_short_and_translated() -> None:
    event = make_event()
    item = make_item(event)

    assert render_slot_reminder_push(make_recipient(), event, item) == (
        "Reminder: Opening keynote",
        "Opening keynote starts at 11:00.",
    )
    assert render_schedule_change_push(
        make_recipient(locale=Language.SK),
        event,
        item,
    ) == (
        "Zmena programu: Opening keynote",
        "Aktualizované: 11:00–12:00",
    )


def test_reminder_html_escapes_the_item_title() -> None:
    event = make_event()
    item = make_item(event, title="<script>alert(1)</script>")

    content = render_slot_reminder(make_recipient(), event, item, app_url=APP_URL)

    assert "<script>" not in content.html_body
    assert "&lt;script&gt;" in content.html_body
