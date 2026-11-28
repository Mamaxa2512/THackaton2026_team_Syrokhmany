"""Service providers for the `tasks` domain."""

from typing import Annotated

from fastapi import Depends

from app.core.dependencies import SessionDep
from app.tasks.service import TaskService


def get_task_service(session: SessionDep) -> TaskService:
    return TaskService(session)


TaskServiceDep = Annotated[TaskService, Depends(get_task_service)]
