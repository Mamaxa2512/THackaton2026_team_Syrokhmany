"""Dependencies for cross-cutting infrastructure."""

from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.clock import Clock
from app.core.config import Settings
from app.core.email import EmailSender
from app.core.ratelimit import RateLimiter
from app.core.webpush import WebPushSender
from app.db.session import get_session


def get_clock(request: Request) -> Clock:
    clock: Clock = request.app.state.clock
    return clock


def get_email_sender(request: Request) -> EmailSender:
    sender: EmailSender = request.app.state.email_sender
    return sender


def get_web_push_sender(request: Request) -> WebPushSender:
    sender: WebPushSender = request.app.state.web_push_sender
    return sender


def get_rate_limiter(request: Request) -> RateLimiter:
    limiter: RateLimiter = request.app.state.rate_limiter
    return limiter


def get_app_settings(request: Request) -> Settings:
    settings: Settings = request.app.state.settings
    return settings


SessionDep = Annotated[AsyncSession, Depends(get_session, scope="function")]
SettingsDep = Annotated[Settings, Depends(get_app_settings)]
ClockDep = Annotated[Clock, Depends(get_clock)]
EmailSenderDep = Annotated[EmailSender, Depends(get_email_sender)]
WebPushSenderDep = Annotated[WebPushSender, Depends(get_web_push_sender)]
RateLimiterDep = Annotated[RateLimiter, Depends(get_rate_limiter)]
