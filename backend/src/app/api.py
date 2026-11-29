from fastapi import APIRouter

from app.agenda.manage_router import router as agenda_manage_router
from app.agenda.public_router import router as public_event_router
from app.agenda.speakers_router import router as speakers_router
from app.auth.router import me_router
from app.auth.router import router as auth_router
from app.calendars.router import callback_router as calendar_callback_router
from app.calendars.router import router as calendar_router
from app.calendars.router import sync_router as calendar_sync_router
from app.events.manage_router import router as events_manage_router
from app.events.perks_router import router as event_perks_router
from app.events.router import router as events_router
from app.events.venues_router import router as venues_router
from app.notifications.registration_router import router as registration_router
from app.notifications.updates_router import router as event_updates_router
from app.organizers.router import router as organizers_router
from app.participation.router import (
    expectations_router,
    feedback_router,
    plan_router,
    questions_router,
)
from app.participation.router import registration_router as participation_router
from app.tasks.router import router as tasks_router
from app.users.router import router as users_devices_router

api_router = APIRouter(prefix="/api/v1")

api_router.include_router(auth_router)
api_router.include_router(me_router)
api_router.include_router(users_devices_router, tags=["users"])
api_router.include_router(plan_router, prefix="/users/me", tags=["participation"])
api_router.include_router(registration_router, prefix="/events", tags=["registrations"])
api_router.include_router(participation_router, prefix="/events", tags=["registrations"])
api_router.include_router(feedback_router, prefix="/events")
api_router.include_router(questions_router, prefix="/events")
api_router.include_router(expectations_router, prefix="/events")
api_router.include_router(event_updates_router, prefix="/events", tags=["event updates"])
api_router.include_router(events_router, prefix="/events", tags=["events"])
api_router.include_router(public_event_router, prefix="/events", tags=["events"])
api_router.include_router(events_manage_router)
api_router.include_router(event_perks_router)
api_router.include_router(agenda_manage_router)
api_router.include_router(speakers_router)
api_router.include_router(venues_router)
api_router.include_router(tasks_router)

api_router.include_router(organizers_router)
api_router.include_router(calendar_router)
api_router.include_router(calendar_sync_router)
api_router.include_router(calendar_callback_router)
