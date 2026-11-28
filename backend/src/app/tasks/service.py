"""Use cases for staff tasks: assignments, statuses and the task list."""

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.agenda.service import AgendaService
from app.core.clock import Clock
from app.core.errors import Conflict, Forbidden, NotFound, Validation
from app.events.enums import EventStatus
from app.events.schemas import EventSummary
from app.events.service import MANAGE_ROLES, EventService
from app.organizers.enums import EventRole, OrganizerRole
from app.organizers.service import OrganizerService
from app.tasks.enums import TaskStatus
from app.tasks.models import Task
from app.tasks.repository import TaskRepository
from app.tasks.schemas import TaskCreate, TaskList, TaskRead, TaskUpdate
from app.users.models import UserStatus
from app.users.schemas import UserRead
from app.users.service import UserService

ALL_ORGANIZER_ROLES = frozenset(OrganizerRole)
READER_EVENT_ROLES = frozenset({EventRole.LEAD, EventRole.STAFF, EventRole.VOLUNTEER})
LEAD_EVENT_ROLE = frozenset({EventRole.LEAD})
NON_NULL_UPDATE_FIELDS = frozenset({"title", "status", "priority"})
ALLOWED_TRANSITIONS: dict[TaskStatus, frozenset[TaskStatus]] = {
    TaskStatus.TODO: frozenset({TaskStatus.IN_PROGRESS, TaskStatus.BLOCKED}),
    TaskStatus.IN_PROGRESS: frozenset({TaskStatus.TODO, TaskStatus.BLOCKED, TaskStatus.DONE}),
    TaskStatus.BLOCKED: frozenset({TaskStatus.TODO, TaskStatus.IN_PROGRESS}),
    TaskStatus.DONE: frozenset({TaskStatus.IN_PROGRESS}),
}


class TaskService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._repository = TaskRepository(session)
        self._events = EventService(session)
        self._organizers = OrganizerService(session)
        self._users = UserService(session)
        self._agenda = AgendaService(session)

    @staticmethod
    def _to_read(task: Task) -> TaskRead:
        return TaskRead.model_validate(task)

    @staticmethod
    def _require_editable(event: EventSummary) -> None:
        if event.status == EventStatus.CANCELLED:
            raise Conflict("Cancelled events cannot be edited", code="event_cancelled")

    @staticmethod
    def _check_transition(current: TaskStatus, target: TaskStatus) -> None:
        if current == target:
            return
        if target not in ALLOWED_TRANSITIONS[current]:
            raise Conflict(
                f"Invalid transition {current} -> {target}",
                code="task_status_transition",
            )

    @staticmethod
    def _reject_explicit_null(data: dict[str, object]) -> None:
        for field, value in data.items():
            if value is None and field in NON_NULL_UPDATE_FIELDS:
                raise Validation(f"{field} cannot be null")

    async def _event(self, event_id: UUID) -> EventSummary:
        return await self._events.get_event_summary(event_id)

    async def _require_manager(self, event: EventSummary, user: UserRead) -> None:
        self._organizers.require_active(user)
        try:
            await self._organizers.require_role(event.organizer.id, user, MANAGE_ROLES)
            return
        except Forbidden as exc:
            if exc.code == "inactive_user":
                raise
        try:
            await self._organizers.require_event_role(
                event.id,
                user,
                LEAD_EVENT_ROLE,
                organizer_id=event.organizer.id,
            )
        except Forbidden as exc:
            if exc.code == "inactive_user":
                raise
            raise Forbidden(
                "Insufficient task permissions",
                code="task_access_denied",
            ) from exc

    async def _require_reader(self, event: EventSummary, user: UserRead) -> None:
        self._organizers.require_active(user)
        try:
            await self._organizers.require_role(event.organizer.id, user, ALL_ORGANIZER_ROLES)
            return
        except Forbidden as exc:
            if exc.code == "inactive_user":
                raise
        try:
            await self._organizers.require_event_role(
                event.id,
                user,
                READER_EVENT_ROLES,
                organizer_id=event.organizer.id,
            )
        except Forbidden as exc:
            if exc.code == "inactive_user":
                raise
            raise Forbidden(
                "Insufficient task permissions",
                code="task_access_denied",
            ) from exc

    async def _validate_assignee(self, assignee_id: UUID | None) -> None:
        if assignee_id is None:
            return
        try:
            assignee = await self._users.get_user(assignee_id)
        except NotFound as exc:
            raise NotFound("Assignee not found", code="assignee_not_found") from exc
        # An inactive account cannot act on a task; reject it as invalid input.
        if assignee.status != UserStatus.ACTIVE:
            raise Validation("Assignee is not active", code="assignee_unavailable")

    async def _validate_agenda_item(self, event_id: UUID, agenda_item_id: UUID | None) -> None:
        if agenda_item_id is None:
            return
        await self._agenda.ensure_item_in_event(event_id, agenda_item_id)

    async def _load_task(self, event_id: UUID, task_id: UUID) -> Task:
        task = await self._repository.get_task(event_id, task_id)
        if task is None:
            raise NotFound("Task not found", code="task_not_found")
        return task

    async def list_tasks(
        self,
        event_id: UUID,
        user: UserRead,
        *,
        assignee_id: UUID | None,
        limit: int,
        offset: int,
    ) -> TaskList:
        event = await self._event(event_id)
        await self._require_reader(event, user)
        tasks, total = await self._repository.list_tasks(
            event.id,
            assignee_id=assignee_id,
            limit=limit,
            offset=offset,
        )
        return TaskList(
            items=[self._to_read(task) for task in tasks],
            total=total,
            limit=limit,
            offset=offset,
        )

    async def get_task(self, event_id: UUID, task_id: UUID, user: UserRead) -> TaskRead:
        event = await self._event(event_id)
        await self._require_reader(event, user)
        task = await self._load_task(event.id, task_id)
        return self._to_read(task)

    async def create_task(
        self,
        event_id: UUID,
        payload: TaskCreate,
        user: UserRead,
    ) -> TaskRead:
        event = await self._event(event_id)
        await self._require_manager(event, user)
        self._require_editable(event)
        await self._validate_assignee(payload.assignee_id)
        await self._validate_agenda_item(event.id, payload.agenda_item_id)

        task = Task(
            event_id=event.id,
            title=payload.title,
            description=payload.description,
            status=TaskStatus.TODO,
            priority=payload.priority,
            due_at=payload.due_at,
            assignee_id=payload.assignee_id,
            created_by_id=user.id,
            agenda_item_id=payload.agenda_item_id,
            completed_at=None,
        )
        await self._repository.add_task(task)
        created = await self._load_task(event.id, task.id)
        return self._to_read(created)

    async def update_task(
        self,
        event_id: UUID,
        task_id: UUID,
        payload: TaskUpdate,
        user: UserRead,
        clock: Clock,
    ) -> TaskRead:
        event = await self._event(event_id)
        task = await self._load_task(event.id, task_id)

        data = payload.model_dump(exclude_unset=True)
        is_status_only = not data or set(data) <= {"status"}
        if is_status_only and task.assignee_id == user.id:
            self._organizers.require_active(user)
        else:
            await self._require_manager(event, user)
        self._require_editable(event)

        self._reject_explicit_null(data)
        status = data.pop("status", None)

        if "assignee_id" in data:
            await self._validate_assignee(data["assignee_id"])
        if "agenda_item_id" in data:
            await self._validate_agenda_item(event.id, data["agenda_item_id"])

        if status is not None:
            self._check_transition(task.status, status)

        for field, value in data.items():
            setattr(task, field, value)
        if status is not None and status != task.status:
            task.completed_at = clock.now() if status == TaskStatus.DONE else None
            task.status = status

        await self._session.flush()
        updated = await self._load_task(event.id, task.id)
        return self._to_read(updated)
