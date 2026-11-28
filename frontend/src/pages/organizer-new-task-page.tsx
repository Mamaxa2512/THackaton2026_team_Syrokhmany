import { Check } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import {
  useCreateEventTask,
  useEventDetail,
} from '@/features/events/use-events'
import { cn } from '@/shared/lib/cn'
import { Avatar } from '@/shared/ui/avatar'
import { Button } from '@/shared/ui/button'
import { Input } from '@/shared/ui/input'
import { ScreenLayout } from '@/shared/ui/screen-layout'
import { useToast } from '@/shared/ui/toast'

export function OrganizerNewTaskPage() {
  const { slug = '' } = useParams()
  const navigate = useNavigate()
  const { showToast } = useToast()
  const { data: event } = useEventDetail(slug)
  const createTaskMutation = useCreateEventTask(slug)

  const assignableMembers = (event?.team ?? []).filter((m) => !m.isOwner)
  const teamList =
    assignableMembers.length > 0 ? assignableMembers : (event?.team ?? [])

  const [title, setTitle] = useState('')
  const [assigneeId, setAssigneeId] = useState<string | null>(
    teamList[1]?.userId ?? teamList[0]?.userId ?? null,
  )
  const [dueDate, setDueDate] = useState('2027-03-10')
  const [error, setError] = useState<string | null>(null)

  const effectiveAssignee =
    assigneeId ?? teamList[0]?.userId ?? null

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault()
    if (!title.trim()) {
      setError('Describe what needs to be done')
      return
    }
    setError(null)
    await createTaskMutation.mutateAsync({
      title,
      assigneeId: effectiveAssignee,
      dueAt: dueDate ? new Date(`${dueDate}T12:00:00Z`).toISOString() : null,
    })
    showToast('Task assigned and teammate notified', 'success')
    navigate(`/organizer/events/${slug}/tasks`, { replace: true })
  }

  return (
    <ScreenLayout
      headerVariant="back"
      title="New task"
      tabRole="organizer"
      activeTab="tasks"
      eventSlug={slug}
      bottomAction={
        <Button
          variant="primary"
          fullWidth
          disabled={createTaskMutation.isPending}
          onClick={handleSubmit}
        >
          {createTaskMutation.isPending ? 'Assigning...' : 'Assign task'}
        </Button>
      }
    >
      <form onSubmit={handleSubmit} className="space-y-5 pt-2" noValidate>
        <Input
          label="Task"
          placeholder="What needs to be done?"
          value={title}
          onChange={(e) => {
            setTitle(e.target.value)
            if (error) setError(null)
          }}
          error={error ?? undefined}
          autoFocus
        />

        <div className="space-y-2.5">
          <span className="block text-[13px] font-medium text-muted-foreground">
            Assign to
          </span>
          <div className="space-y-2.5">
            {teamList.map((member) => {
              const selected = effectiveAssignee === member.userId
              return (
                <button
                  key={member.id}
                  type="button"
                  onClick={() => setAssigneeId(member.userId)}
                  className={cn(
                    'flex min-h-[60px] w-full cursor-pointer items-center justify-between rounded-[16px] px-4 py-3 text-left transition-all focus-visible:outline-2 focus-visible:outline-ring',
                    selected
                      ? 'border-2 border-primary bg-primary-soft/50'
                      : 'bg-surface hover:bg-surface-strong/70',
                  )}
                >
                  <div className="flex items-center gap-3">
                    <Avatar name={member.name} size={32} />
                    <span className="text-[16px] font-bold text-foreground">
                      {member.name}
                    </span>
                  </div>
                  {selected && (
                    <span className="inline-flex h-7 w-7 items-center justify-center rounded-full bg-primary text-white">
                      <Check className="h-4 w-4" strokeWidth={2.8} />
                    </span>
                  )}
                </button>
              )
            })}
          </div>
        </div>

        <Input
          label="Due date"
          type="date"
          value={dueDate}
          onChange={(e) => setDueDate(e.target.value)}
        />
      </form>
    </ScreenLayout>
  )
}
