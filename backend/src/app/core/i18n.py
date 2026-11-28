"""Locale helpers shared by emails and other outbound text."""

from datetime import date
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from app.core.enums import Language

SUPPORTED_LOCALES = (Language.EN, Language.SK, Language.RU)

_MONTHS: dict[Language, tuple[str, ...]] = {
    Language.EN: (
        "January",
        "February",
        "March",
        "April",
        "May",
        "June",
        "July",
        "August",
        "September",
        "October",
        "November",
        "December",
    ),
    Language.SK: (
        "januára",
        "februára",
        "marca",
        "apríla",
        "mája",
        "júna",
        "júla",
        "augusta",
        "septembra",
        "októbra",
        "novembra",
        "decembra",
    ),
    Language.RU: (
        "января",
        "февраля",
        "марта",
        "апреля",
        "мая",
        "июня",
        "июля",
        "августа",
        "сентября",
        "октября",
        "ноября",
        "декабря",
    ),
}


def normalize_locale(locale: Language | str) -> Language:
    """Map `OTHER` and unknown values to the English fallback."""
    try:
        value = Language(locale)
    except ValueError:
        return Language.EN
    return value if value in SUPPORTED_LOCALES else Language.EN


def resolve_timezone(name: str) -> ZoneInfo:
    try:
        return ZoneInfo(name)
    except ZoneInfoNotFoundError, ValueError:
        return ZoneInfo("UTC")


def format_date(value: date, locale: Language) -> str:
    language = normalize_locale(locale)
    month = _MONTHS[language][value.month - 1]
    if language == Language.EN:
        return f"{month} {value.day}, {value.year}"
    if language == Language.SK:
        return f"{value.day}. {month} {value.year}"
    return f"{value.day} {month} {value.year}"
