"""Service providers for the `participation` domain."""

from typing import Annotated

from fastapi import Depends

from app.core.dependencies import SessionDep
from app.participation.service import ParticipationService


def get_participation_service(session: SessionDep) -> ParticipationService:
    return ParticipationService(session)


ParticipationServiceDep = Annotated[ParticipationService, Depends(get_participation_service)]
