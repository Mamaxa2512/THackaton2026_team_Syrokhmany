"""Outbound email behind an interface, so tests never touch SMTP."""

import asyncio
import smtplib
from dataclasses import dataclass
from email.message import EmailMessage as MIMEMessage
from typing import Protocol


@dataclass(frozen=True)
class EmailMessage:
    to: str
    subject: str
    text: str


class EmailSender(Protocol):
    async def send(self, message: EmailMessage) -> None: ...


class SmtpEmailSender:
    def __init__(self, *, host: str, port: int, sender: str) -> None:
        self._host = host
        self._port = port
        self._sender = sender

    async def send(self, message: EmailMessage) -> None:
        await asyncio.to_thread(self._send, message)

    def _send(self, message: EmailMessage) -> None:
        mime = MIMEMessage()
        mime["From"] = self._sender
        mime["To"] = message.to
        mime["Subject"] = message.subject
        mime.set_content(message.text)

        with smtplib.SMTP(self._host, self._port, timeout=10) as smtp:
            smtp.send_message(mime)
