from fastapi import APIRouter

api_router = APIRouter(prefix="/api/v1")

# Domain routers are mounted here as they appear, for example:
# api_router.include_router(events_router, prefix="/events", tags=["events"])
