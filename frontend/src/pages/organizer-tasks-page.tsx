import { Check } from 'lucide-react'
import { useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import type { StaffTask, TaskStatus } from '@/entities/domain'
import {
  useEventDetail,
  useEventTasks,
  useUpdateEventTask,
} from '@/features/events/use-events'
import { cn } from '@/shared/lib/cn'
import { Avatar } from '@/shared/ui/avatar'
import { BottomSheet } from '@/shared/ui/bottom-sheet'
import { Button } from '@/shared/ui/button'
import { Chip } from '@/shared/ui/chip'
import { ScreenLayout } from '@/shared/ui/screen-layout'
import { TaskSticker } from '@/shared/ui/task-sticker'
import { useToast } from '@/shared/ui/toast'

type TaskFilter = 'ALL' | 'TODO' | 'IN_PROGRESS' | 'DONE'

const FILTERS: Array<{ value: TaskFilter; label: string }> = [
  { value: 'ALL', label: 'All' },
  { value: 'TODO', label: 'To do' },
  { value: 'IN_PROGRESS', label: 'In progress' },
  { value: 'DONE', label: 'Done' },
]

const STATUS_OPTIONS: Array<{ value: TaskStatus; label: string }> = [
  { value: 'TODO', label: 'To do' },
  { value: 'IN_PROGRESS', label: 'In progress' },
  { value: 'BLOCKED', label: 'Blocked' },
  { value: 'DONE', label: 'Done' },
]

export function OrganizerTasksPage() {
  const { slug = '' } = useParams()
  const navigate = useNavigate()
  const { showToast } = useToast()
  const { data: event } = useEventDetail(slug)
  const { data: tasks = [], isPending } = useEventTasks(slug)
  const updateTaskMutation = useUpdateEventTask(slug)

  const [filter, setFilter] = useState<TaskFilter>('ALL')
  const [selectedTask, setSelectedTask] = useState<StaffTask | null>(null)

  const filteredTasks = tasks.filter((task) => {
    if (filter === 'ALL') return true
    if (filter === 'TODO') {
      return task.status === 'TODO' || task.status === 'BLOCKED'
    }
    return task.status === filter
  })

  const handleStatusChange = async (status: TaskStatus) => {
    if (!selectedTask) return
    const updated = await updateTaskMutation.mutateAsync({
      taskId: selectedTask.id,
      payload: { status },
    })
    setSelectedTask(updated)
    showToast(`Task moved to ${status.replace('_', ' ')}`, 'success')
  }

  const handleAssigneeChange = async (assigneeId: string) => {
    if (!selectedTask) return
    const updated = await updateTaskMutation.mutateAsync({
      taskId: selectedTask.id,
      payload: { assigneeId },
    })
    setSelectedTask(updated)
    showToast(`Reassigned to ${updated.assigneeName}`, 'success')
  }

  return (
    <ScreenLayout
      headerVariant="back"
      title="Tasks"
      tabRole="organizer"
      activeTab="tasks"
      eventSlug={slug}
      bottomAction={
        <Button
          variant="primary"
          fullWidth
          onClick={() => navigate(`/organizer/events/${slug}/tasks/new`)}
        >
          New task
        </Button>
      }
    >
      <div className="space-y-5 pt-2">
        <div className="flex flex-wrap items-center gap-2">
          {FILTERS.map((f) => (
            <Chip
              key={f.value}
              active={filter === f.value}
              onClick={() => setFilter(f.value)}
            >
              {f.label}
            </Chip>
          ))}
        </div>

        {isPending && (
          <div className="grid grid-cols-2 gap-3.5">
            {[1, 2, 3, 4].map((i) => (
              <div
                key={i}
                className="h-[156px] animate-pulse rounded-[14px] bg-surface"
              />
            ))}
          </div>
        )}

        {!isPending && filteredTasks.length === 0 && (
          <div className="rounded-[16px] bg-surface p-6 text-center text-[14px] text-muted-foreground">
            No tasks match this filter.
          </div>
        )}

        <div className="grid grid-cols-2 gap-3.5 px-0.5 py-1">
          {filteredTasks.map((task, idx) => (
            <TaskSticker
              key={task.id}
              task={task}
              index={idx}
              onClick={() => setSelectedTask(task)}
            />
          ))}
        </div>
      </div>

      <BottomSheet
        open={Boolean(selectedTask)}
        title={selectedTask?.title ?? 'Task'}
        onClose={() => setSelectedTask(null)}
      >
        {selectedTask && (
          <div className="space-y-5">
            {selectedTask.description && (
              <p className="text-[14px] text-muted-foreground">
                {selectedTask.description}
              </p>
            )}

            <div className="space-y-2">
              <p className="text-[13px] font-medium text-muted-foreground">
                Status
              </p>
              <div className="grid grid-cols-2 gap-2">
                {STATUS_OPTIONS.map((opt) => (
                  <Chip
                    key={opt.value}
                    active={selectedTask.status === opt.value}
                    onClick={() => handleStatusChange(opt.value)}
                    className="w-full"
                  >
                    {opt.label}
                  </Chip>
                ))}
              </div>
            </div>

            {event && event.team.length > 0 && (
              <div className="space-y-2">
                <p className="text-[13px] font-medium text-muted-foreground">
                  Assignee
                </p>
                <div className="space-y-2">
                  {event.team.map((member) => {
                    const active = selectedTask.assigneeId === member.userId
                    return (
                      <button
                        key={member.id}
                        type="button"
                        onClick={() => handleAssigneeChange(member.userId)}
                        className={cn(
                          'flex w-full cursor-pointer items-center justify-between rounded-[14px] px-3.5 py-2.5 text-left transition-colors',
                          active
                            ? 'border-2 border-primary bg-primary-soft/50'
                            : 'bg-surface hover:bg-surface-strong/70',
                        )}
                      >
                        <div className="flex items-center gap-3">
                          <Avatar name={member.name} size={32} />
                          <span className="text-[15px] font-semibold text-foreground">
                            {member.name}
                          </span>
                        </div>
                        {active && (
                          <span className="inline-flex h-6 w-6 items-center justify-center rounded-full bg-primary text-white">
                            <Check className="h-3.5 w-3.5" strokeWidth={3} />
                          </span>
                        )}
                      </button>
                    )
                  })}
                </div>
              </div>
            )}

            <Button
              variant="secondary"
              fullWidth
              onClick={() => setSelectedTask(null)}
            >
              Done
            </Button>
          </div>
        )}
      </BottomSheet>
    </ScreenLayout>
  )
}
