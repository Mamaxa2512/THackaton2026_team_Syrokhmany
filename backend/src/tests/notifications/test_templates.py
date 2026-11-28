from datetime import UTC, date, datetime, timedelta
from uuid import uuid4

from app.agenda.enums import AgendaItemType
from app.agenda.schemas import AgendaItemRead, RoomRead, TimeSlotRead
from app.auth.emails import login_code_message
from app.core.enums import Language
from app.events.calendar import build_event_calendar
from app.events.enums import EventStatus, EventType, EventVisibility
from app.events.schemas import EventSummary, VenueRead
from app.notifications.templates import (
    DigestSlot,
    EmailRecipient,
    render_day_digest,
    render_registration_confirmation,
)
from app.organizers.schemas import OrganizerSummary
from app.participation.calendar import build_plan_calendar

EVENT_START = datetime(2026, 5, 1, 9, 0, tzinfo=UTC)


def make_event(**overrides: object) -> EventSummary:
    values: dict[str, object] = {
        "id": uuid4(),
        "slug": "demo",
        "title": "Demo Conference",
        "description": "A demo event",
        "type": EventType.CONFERENCE,
        "status": EventStatus.PUBLISHED,
        "visibility": EventVisibility.PUBLIC,
        "start_at": EVENT_START,
        "end_at": datetime(2026, 5, 1, 17, 0, tzinfo=UTC),
        "timezone": "Europe/Berlin",
        "default_language": Language.EN,
        "registration_required": True,
        "organizer": OrganizerSummary(
            id=uuid4(),
            name="Telekom Events",
            slug="telekom-events",
            description=None,
            logo_url=None,
        ),
        "venue": VenueRead(id=uuid4(), name="Telekom Hall", address="Bonn"),
    }
    values.update(overrides)
    return EventSummary.model_validate(values)


def make_recipient(**overrides: object) -> EmailRecipient:
    values: dict[str, object] = {
        "email": "ada@example.com",
        "name": "Ada",
        "locale": Language.EN,
        "timezone": "Europe/Berlin",
    }
    values.update(overrides)
    return EmailRecipient(
        email=str(values["email"]),
        name=str(values["name"]),
        locale=values["locale"] if isinstance(values["locale"], Language) else Language.EN,
        timezone=str(values["timezone"]),
    )


def make_slot(title: str, start_at: datetime, **overrides: object) -> DigestSlot:
    values: dict[str, object] = {
        "title": title,
        "start_at": start_at,
        "end_at": start_at + timedelta(hours=1),
    }
    values.update(overrides)
    return DigestSlot(
        title=str(values["title"]),
        start_at=values["start_at"] if isinstance(values["start_at"], datetime) else start_at,
        end_at=values["end_at"] if isinstance(values["end_at"], datetime) else start_at,
        room=values.get("room") if isinstance(values.get("room"), str) else None,
        track=values.get("track") if isinstance(values.get("track"), str) else None,
    )


def test_registration_confirmation_is_translated() -> None:
    event = make_event()
    subjects = {
        locale: render_registration_confirmation(
            make_recipient(locale=locale),
            event,
            app_url="http://localhost:5173",
        ).subject
        for locale in (Language.EN, Language.SK, Language.RU)
    }

    assert subjects[Language.EN].startswith("You're registered")
    assert subjects[Language.SK].startswith("Ste zaregistrovaní")
    assert subjects[Language.RU].startswith("Вы зарегистрированы")


def test_digest_contains_exactly_selected_slots() -> None:
    day = date(2026, 5, 1)
    selected = make_slot("Opening keynote", EVENT_START)
    also_selected = make_slot("Lunch", datetime(2026, 5, 1, 12, 0, tzinfo=UTC))
    not_selected = make_slot("Evening party", datetime(2026, 5, 1, 19, 0, tzinfo=UTC))

    content = render_day_digest(
        make_recipient(),
        make_event(),
        day,
        [selected, also_selected],
        app_url="http://localhost:5173",
    )

    assert selected.title in content.text_body
    assert also_selected.title in content.text_body
    assert not_selected.title not in content.text_body
    assert content.text_body.count("\n- ") == 2


def test_digest_times_follow_the_user_timezone() -> None:
    content = render_day_digest(
        make_recipient(timezone="America/New_York"),
        make_event(),
        date(2026, 5, 1),
        [make_slot("Opening keynote", EVENT_START)],
        app_url="http://localhost:5173",
    )

    assert "05:00–06:00" in content.text_body
    assert "America/New_York" in content.text_body


def test_digest_html_escapes_dynamic_text() -> None:
    content = render_day_digest(
        make_recipient(),
        make_event(title="<script>alert(1)</script>"),
        date(2026, 5, 1),
        [make_slot("<b>Opening</b>", EVENT_START)],
        app_url="http://localhost:5173",
    )

    assert "<script>" not in content.html_body
    assert "&lt;script&gt;" in content.html_body
    assert "<b>Opening</b>" not in content.html_body


def test_sign_in_code_template_supports_every_language() -> None:
    code = "12345678"
    subjects = {
        locale: login_code_message(
            to="ada@example.com",
            code=code,
            ttl_minutes=10,
            locale=locale,
        ).subject
        for locale in (Language.EN, Language.SK, Language.RU)
    }
    text_bodies = {
        locale: login_code_message(
            to="ada@example.com",
            code=code,
            ttl_minutes=10,
            locale=locale,
        ).text
        for locale in (Language.EN, Language.SK, Language.RU)
    }

    assert subjects[Language.EN] == "Your sign-in code"
    assert subjects[Language.SK] == "Váš prihlasovací kód"
    assert subjects[Language.RU] == "Ваш код для входа"
    for locale in (Language.EN, Language.SK, Language.RU):
        assert code in text_bodies[locale]
        assert "10" in text_bodies[locale]


def test_event_calendar_uses_utc_and_crlf() -> None:
    calendar = build_event_calendar(
        make_event(),
        app_url="http://localhost:5173",
        now=datetime(2026, 4, 1, tzinfo=UTC),
    )

    assert calendar.startswith(b"BEGIN:VCALENDAR\r\n")
    assert calendar.endswith(b"END:VCALENDAR\r\n")
    assert b"DTSTART:20260501T090000Z\r\n" in calendar
    assert b"DTEND:20260501T170000Z\r\n" in calendar
    assert b"LOCATION:Telekom Hall\\, Bonn\r\n" in calendar
    assert b"DTSTAMP:20260401T000000Z\r\n" in calendar


def test_calendar_folds_long_lines() -> None:
    calendar = build_event_calendar(
        make_event(title="A very long title " * 10),
        app_url="http://localhost:5173",
        now=datetime(2026, 4, 1, tzinfo=UTC),
    )

    for line in calendar.split(b"\r\n"):
        assert len(line) <= 75


def test_plan_calendar_contains_only_selected_items() -> None:
    event = make_event()
    selected = AgendaItemRead(
        id=uuid4(),
        event_id=event.id,
        title="Opening keynote",
        type=AgendaItemType.MAIN_PROGRAM,
        order=0,
        time_slot=TimeSlotRead(
            start_at=EVENT_START,
            end_at=datetime(2026, 5, 1, 10, 0, tzinfo=UTC),
            timezone="Europe/Berlin",
        ),
        room=RoomRead(
            id=uuid4(),
            name="Room A",
            floor="1",
            capacity=80,
            map_x=None,
            map_y=None,
        ),
    )
    other = selected.model_copy(update={"id": uuid4(), "title": "Not selected"})

    calendar = build_plan_calendar(
        event,
        [selected],
        app_url="http://localhost:5173",
        now=datetime(2026, 4, 1, tzinfo=UTC),
    )

    assert selected.title.encode() in calendar
    assert other.title.encode() not in calendar
    assert f"agenda-item-{selected.id}@event-experience".encode() in calendar
