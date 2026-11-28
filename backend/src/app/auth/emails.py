"""Email content for sign-in codes."""

from app.core.email import EmailMessage


def login_code_message(*, to: str, code: str, ttl_minutes: int) -> EmailMessage:
    return EmailMessage(
        to=to,
        subject="Your sign-in code",
        text=(
            f"Your sign-in code is {code}.\n\n"
            f"It expires in {ttl_minutes} minutes. "
            "If you did not request it, you can ignore this email."
        ),
    )
