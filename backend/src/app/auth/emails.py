"""Email content for sign-in codes, localized for every supported language."""

from html import escape

from app.core.email import EmailMessage
from app.core.enums import Language
from app.core.i18n import normalize_locale

_STRINGS: dict[Language, dict[str, str]] = {
    Language.EN: {
        "greeting": "Hi {name},",
        "subject": "Your sign-in code",
        "text": "Your sign-in code is {code}. It expires in {minutes} minutes.",
        "ignore": "If you didn't request this code, you can ignore this email.",
    },
    Language.SK: {
        "greeting": "Dobrý deň, {name},",
        "subject": "Váš prihlasovací kód",
        "text": "Váš prihlasovací kód je {code}. Platí {minutes} minút.",
        "ignore": "Ak ste o kód nežiadali, tento e-mail môžete ignorovať.",
    },
    Language.RU: {
        "greeting": "Здравствуйте, {name}!",
        "subject": "Ваш код для входа",
        "text": "Ваш код для входа: {code}. Он действует {minutes} минут.",
        "ignore": "Если вы не запрашивали код, проигнорируйте это письмо.",
    },
}


def login_code_message(
    *,
    to: str,
    code: str,
    ttl_minutes: int,
    locale: Language = Language.EN,
    name: str | None = None,
) -> EmailMessage:
    strings = _STRINGS[normalize_locale(locale)]
    display_name = name.strip() if name is not None and name.strip() else to.split("@", 1)[0]
    greeting = strings["greeting"].format(name=display_name)
    text = strings["text"].format(code=code, minutes=ttl_minutes)
    ignore = strings["ignore"]
    return EmailMessage(
        to=to,
        subject=strings["subject"],
        text="\n".join([greeting, "", text, ignore]),
        html=(
            "<!doctype html>"
            '<html><head><meta charset="utf-8"></head>'
            '<body style="font-family:system-ui,sans-serif;line-height:1.5">'
            f"<p>{escape(greeting)}</p>"
            f"<p><strong>{escape(text)}</strong></p>"
            f"<p>{escape(ignore)}</p>"
            "</body></html>"
        ),
    )


_RESET_STRINGS: dict[Language, dict[str, str]] = {
    Language.EN: {
        "greeting": "Hi {name},",
        "subject": "Reset your password",
        "text": "Your password reset code is {code}. It expires in {minutes} minutes.",
        "ignore": "If you didn't request a password reset, you can ignore this email.",
    },
    Language.SK: {
        "greeting": "Dobrý deň, {name},",
        "subject": "Obnovenie hesla",
        "text": "Váš kód na obnovenie hesla je {code}. Platí {minutes} minút.",
        "ignore": "Ak ste o obnovenie hesla nežiadali, tento e-mail môžete ignorovať.",
    },
    Language.RU: {
        "greeting": "Здравствуйте, {name}!",
        "subject": "Сброс пароля",
        "text": "Ваш код для сброса пароля: {code}. Он действует {minutes} минут.",
        "ignore": "Если вы не запрашивали сброс пароля, проигнорируйте это письмо.",
    },
}


def password_reset_message(
    *,
    to: str,
    code: str,
    ttl_minutes: int,
    locale: Language = Language.EN,
    name: str | None = None,
) -> EmailMessage:
    strings = _RESET_STRINGS[normalize_locale(locale)]
    display_name = name.strip() if name is not None and name.strip() else to.split("@", 1)[0]
    greeting = strings["greeting"].format(name=display_name)
    text = strings["text"].format(code=code, minutes=ttl_minutes)
    ignore = strings["ignore"]
    return EmailMessage(
        to=to,
        subject=strings["subject"],
        text="\n".join([greeting, "", text, ignore]),
        html=(
            "<!doctype html>"
            '<html><head><meta charset="utf-8"></head>'
            '<body style="font-family:system-ui,sans-serif;line-height:1.5">'
            f"<p>{escape(greeting)}</p>"
            f"<p><strong>{escape(text)}</strong></p>"
            f"<p>{escape(ignore)}</p>"
            "</body></html>"
        ),
    )
