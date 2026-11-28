import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import api_router
from app.calendars.providers import CalendarProviders, build_calendar_providers
from app.core.clock import Clock, SystemClock
from app.core.config import Settings, get_settings
from app.core.csrf import OriginCheckMiddleware
from app.core.dev_router import router as dev_router
from app.core.email import EmailSender, SmtpEmailSender
from app.core.errors import register_exception_handlers
from app.core.health import router as health_router
from app.core.logging import configure_logging
from app.core.ratelimit import RateLimiter
from app.core.webpush import DisabledWebPushSender, PyWebPushSender, WebPushSender
from app.db.session import get_engine

logger = logging.getLogger(__name__)

LOCAL_ORIGINS = frozenset(
    {
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:4173",
    }
)


def _allowed_origins(settings: Settings) -> set[str]:
    origins = {settings.app_url.rstrip("/")}
    if settings.app_env == "local":
        origins.update(LOCAL_ORIGINS)
    return origins


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    yield
    await get_engine().dispose()
    get_engine.cache_clear()


def create_app(
    settings: Settings | None = None,
    *,
    clock: Clock | None = None,
    email_sender: EmailSender | None = None,
    web_push_sender: WebPushSender | None = None,
    rate_limiter: RateLimiter | None = None,
    calendar_providers: CalendarProviders | None = None,
) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level)

    app = FastAPI(
        title="Event Experience API",
        version="0.1.0",
        lifespan=lifespan,
    )
    app_clock = clock or SystemClock()
    app.state.settings = settings
    app.state.clock = app_clock
    app.state.email_sender = email_sender or SmtpEmailSender(
        host=settings.smtp_host,
        port=settings.smtp_port,
        sender=settings.smtp_from,
    )
    app.state.web_push_sender = web_push_sender or (
        PyWebPushSender(settings) if settings.vapid_private_key else DisabledWebPushSender()
    )
    app.state.rate_limiter = rate_limiter or RateLimiter(app_clock)
    app.state.calendar_providers = calendar_providers or build_calendar_providers(settings)

    allowed_origins = _allowed_origins(settings)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=sorted(allowed_origins),
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_middleware(OriginCheckMiddleware, allowed_origins=allowed_origins)

    register_exception_handlers(app)
    app.include_router(health_router)
    app.include_router(api_router)
    if settings.app_env == "local":
        app.include_router(dev_router, prefix="/api/v1")
    return app


app = create_app()
