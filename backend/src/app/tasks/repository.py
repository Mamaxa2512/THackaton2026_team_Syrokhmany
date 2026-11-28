"""Queries for staff tasks, always scoped by event."""

from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import ColumnElement, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.tasks.models import Task


class TaskRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    @staticmethod
    def _conditions(event_id: UUID, assignee_id: UUID | None) -> list[ColumnElement[bool]]:
        conditions: list[ColumnElement[bool]] = [Task.event_id == event_id]
        if assignee_id is not None:
            conditions.append(Task.assignee_id == assignee_id)
        return conditions

    async def list_tasks(
        self,
        event_id: UUID,
        *,
        assignee_id: UUID | None,
        limit: int,
        offset: int,
    ) -> tuple[Sequence[Task], int]:
        conditions = self._conditions(event_id, assignee_id)
        total = await self._session.scalar(
            select(func.count()).select_from(Task).where(*conditions)
        )
        tasks = (
            await self._session.scalars(
                select(Task)
                .where(*conditions)
                .order_by(
                    Task.due_at.asc().nulls_last(),
                    Task.created_at.asc(),
                    Task.id.asc(),
                )
                .limit(limit)
                .offset(offset)
            )
        ).all()
        return tasks, total or 0

    async def get_task(self, event_id: UUID, task_id: UUID) -> Task | None:
        statement = (
            select(Task)
            .where(Task.event_id == event_id, Task.id == task_id)
            .execution_options(populate_existing=True)
        )
        return await self._session.scalar(statement)

    async def add_task(self, task: Task) -> None:
        self._session.add(task)
        await self._session.flush()
