"""SQLAlchemy models: `Task`."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from sqlalchemy import DateTime, Enum, ForeignKey, Index, String, Text, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.tasks.enums import TaskPriority, TaskStatus

if TYPE_CHECKING:
    from app.agenda.models import AgendaItem
    from app.events.models import Event
    from app.users.models import User


class Task(Base):
    """A staff task of a single event, optionally assigned to one user."""

    __tablename__ = "tasks"
    __table_args__ = (Index("ix_tasks_event_due", "event_id", "due_at"),)

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    event_id: Mapped[UUID] = mapped_column(
        ForeignKey("events.id", ondelete="CASCADE"),
        index=True,
    )
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[TaskStatus] = mapped_column(
        Enum(
            TaskStatus,
            name="task_status",
            values_callable=lambda enum: [item.value for item in enum],
        ),
        default=TaskStatus.TODO,
        server_default=TaskStatus.TODO.value,
    )
    priority: Mapped[TaskPriority] = mapped_column(
        Enum(
            TaskPriority,
            name="task_priority",
            values_callable=lambda enum: [item.value for item in enum],
        ),
        default=TaskPriority.NORMAL,
        server_default=TaskPriority.NORMAL.value,
    )
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    assignee_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    created_by_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id"),
        index=True,
    )
    agenda_item_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("agenda_items.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # The targets are imported only for type checking; SQLAlchemy resolves the
    # string names through its registry at runtime.
    event: Mapped[Event] = relationship("Event", lazy="raise")
    assignee: Mapped[User | None] = relationship(
        "User",
        foreign_keys=[assignee_id],
        lazy="raise",
    )
    created_by: Mapped[User] = relationship(
        "User",
        foreign_keys=[created_by_id],
        lazy="raise",
    )
    agenda_item: Mapped[AgendaItem | None] = relationship("AgendaItem", lazy="raise")
