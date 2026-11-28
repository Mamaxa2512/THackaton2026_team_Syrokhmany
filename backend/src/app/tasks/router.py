"""HTTP endpoints for the staff tasks of one event."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, Response

from app.auth.dependencies import CurrentUserDep
from app.core.dependencies import ClockDep
from app.tasks.dependencies import TaskServiceDep
from app.tasks.schemas import TaskCreate, TaskList, TaskRead, TaskUpdate

router = APIRouter(tags=["tasks"])
Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0)]
AssigneeFilter = Annotated[UUID | None, Query(alias="assigneeId")]


@router.get(
    "/events/{event_id}/tasks",
    response_model=TaskList,
    summary="List the staff tasks of an event",
)
async def list_tasks(
    event_id: UUID,
    task_service: TaskServiceDep,
    user: CurrentUserDep,
    assignee_id: AssigneeFilter = None,
    limit: Limit = 20,
    offset: Offset = 0,
) -> TaskList:
    """Return a page of tasks, optionally filtered by assignee."""
    return await task_service.list_tasks(
        event_id,
        user,
        assignee_id=assignee_id,
        limit=limit,
        offset=offset,
    )


@router.post(
    "/events/{event_id}/tasks",
    status_code=201,
    summary="Create a task for an event",
)
async def create_task(
    event_id: UUID,
    payload: TaskCreate,
    response: Response,
    task_service: TaskServiceDep,
    user: CurrentUserDep,
) -> TaskRead:
    result = await task_service.create_task(event_id, payload, user)
    response.headers["Location"] = f"/api/v1/events/{event_id}/tasks/{result.id}"
    return result


@router.get(
    "/events/{event_id}/tasks/{task_id}",
    summary="Get one task of an event",
)
async def get_task(
    event_id: UUID,
    task_id: UUID,
    task_service: TaskServiceDep,
    user: CurrentUserDep,
) -> TaskRead:
    return await task_service.get_task(event_id, task_id, user)


@router.patch(
    "/events/{event_id}/tasks/{task_id}",
    summary="Update a task or move it to another status",
)
async def update_task(
    event_id: UUID,
    task_id: UUID,
    payload: TaskUpdate,
    task_service: TaskServiceDep,
    user: CurrentUserDep,
    clock: ClockDep,
) -> TaskRead:
    return await task_service.update_task(event_id, task_id, payload, user, clock)
