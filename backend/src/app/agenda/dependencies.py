"""Service providers for the `agenda` domain."""

from typing import Annotated

from fastapi import Depends

from app.agenda.service import AgendaService
from app.core.dependencies import SessionDep


def get_agenda_service(session: SessionDep) -> AgendaService:
    return AgendaService(session)


AgendaServiceDep = Annotated[AgendaService, Depends(get_agenda_service)]
