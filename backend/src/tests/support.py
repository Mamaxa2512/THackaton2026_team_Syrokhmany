import re
from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from app.core.email import EmailMessage
from app.core.webpush import WebPushDelivery


class HarnessBase(DeclarativeBase):
    """Metadata for the harness self-test only.

    It is intentionally separate from `app.db.base.Base`, so the table never
    appears in application migrations.
    """


class HarnessRow(HarnessBase):
    __tablename__ = "harness_rows"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column()


class FrozenClock:
    """Deterministic clock for tests that depend on time."""

    def __init__(self, now: datetime | None = None) -> None:
        self._now = now or datetime.now(UTC)

    def now(self) -> datetime:
        return self._now

    def advance(self, **delta: float) -> None:
        self._now += timedelta(**delta)


class FakeEmailSender:
    """Captures outgoing email instead of talking to SMTP."""

    def __init__(self, *, fail: bool = False) -> None:
        self.fail = fail
        self.messages: list[EmailMessage] = []

    async def send(self, message: EmailMessage) -> None:
        if self.fail:
            raise RuntimeError("SMTP is down")
        self.messages.append(message)

    def last_code(self) -> str:
        assert self.messages, "no email was sent"
        match = re.search(r"\b(\d{8})\b", self.messages[-1].text)
        assert match is not None, "the email does not contain an 8-digit code"
        return match.group(1)


class FakeWebPushSender:
    """Captures Web Push sends; can simulate a gone (410/404) endpoint."""

    def __init__(self) -> None:
        self.sends: list[dict[str, str]] = []
        self.gone_endpoints: set[str] = set()
        self.fail = False

    async def send(
        self,
        *,
        endpoint: str,
        p256dh: str,
        auth: str,
        payload: str,
    ) -> WebPushDelivery:
        if self.fail:
            raise RuntimeError("push service is down")
        self.sends.append(
            {"endpoint": endpoint, "p256dh": p256dh, "auth": auth, "payload": payload}
        )
        return WebPushDelivery(
            delivered=endpoint not in self.gone_endpoints, gone=endpoint in self.gone_endpoints
        )

    def mark_gone(self, endpoint: str) -> None:
        self.gone_endpoints.add(endpoint)
