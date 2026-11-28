"""Pydantic schemas for staff tasks."""

from datetime import datetime
from uuid import UUID

from pydantic import AwareDatetime, Field

from app.core.schemas import CamelModel
from app.tasks.enums import TaskPriority, TaskStatus


class TaskCreate(CamelModel):
    """A task is always created in `TODO` by the acting manager."""

    title: str = Field(min_length=1, max_length=200, pattern=r"\S")
    description: str | None = Field(default=None, max_length=10000)
    priority: TaskPriority = TaskPriority.NORMAL
    due_at: AwareDatetime | None = None
    assignee_id: UUID | None = None
    agenda_item_id: UUID | None = None


class TaskUpdate(CamelModel):
    """Partial task update; the service rejects explicit null where it is invalid."""

    title: str | None = Field(default=None, min_length=1, max_length=200, pattern=r"\S")
    description: str | None = Field(default=None, max_length=10000)
    status: TaskStatus | None = None
    priority: TaskPriority | None = None
    due_at: AwareDatetime | None = None
    assignee_id: UUID | None = None
    agenda_item_id: UUID | None = None


class TaskRead(CamelModel):
    id: UUID
    event_id: UUID
    title: str
    description: str | None
    status: TaskStatus
    priority: TaskPriority
    due_at: datetime | None
    assignee_id: UUID | None
    created_by_id: UUID
    agenda_item_id: UUID | None
    created_at: datetime
    completed_at: datetime | None


class TaskList(CamelModel):
    items: list[TaskRead]
    total: int
    limit: int
    offset: int
