from fastapi import APIRouter

from app.agenda.public_router import router as public_event_router
from app.auth.router import me_router
from app.auth.router import router as auth_router
from app.events.manage_router import router as events_manage_router
from app.events.router import router as events_router
from app.events.venues_router import router as venues_router
from app.organizers.router import router as organizers_router

api_router = APIRouter(prefix="/api/v1")

api_router.include_router(auth_router)
api_router.include_router(me_router)
api_router.include_router(events_router, prefix="/events", tags=["events"])
api_router.include_router(public_event_router, prefix="/events", tags=["events"])
api_router.include_router(events_manage_router)
api_router.include_router(venues_router)

api_router.include_router(organizers_router)
