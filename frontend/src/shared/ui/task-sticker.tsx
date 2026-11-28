import type { StaffTask, TaskStatus, TaskStickerColor } from '@/entities/domain'
import { cn } from '@/shared/lib/cn'
import { formatShortDueDate } from '@/shared/lib/date'
import { Avatar } from '@/shared/ui/avatar'

const STATUS_META: Record<TaskStatus, { label: string; colorClass: string }> = {
  TODO: { label: 'TO DO', colorClass: 'text-muted-foreground' },
  IN_PROGRESS: { label: 'IN PROGRESS', colorClass: 'text-[#1D63DC]' },
  BLOCKED: { label: 'BLOCKED', colorClass: 'text-[#C81E1E]' },
  DONE: { label: 'DONE', colorClass: 'text-[#15803D]' },
}

const STICKER_BG: Record<TaskStickerColor, string> = {
  pink: 'bg-primary-soft',
  grey: 'bg-surface',
  white: 'bg-background border border-border',
}

const ROTATIONS = [
  '-rotate-[1.4deg]',
  'rotate-[1.2deg]',
  'rotate-[0.9deg]',
  '-rotate-[1.1deg]',
]

export interface TaskStickerProps {
  task: StaffTask
  index: number
  onClick: () => void
}

export function TaskSticker({ task, index, onClick }: TaskStickerProps) {
  const status = STATUS_META[task.status]
  const bg = STICKER_BG[task.stickerColor ?? 'white']
  const rotation = ROTATIONS[index % ROTATIONS.length]

  return (
    <button
      type="button"
      onClick={onClick}
      className={cn(
        'sticker-shadow flex min-h-[156px] w-full cursor-pointer flex-col justify-between rounded-[14px] p-4 text-left transition-transform hover:scale-[1.01] focus-visible:outline-2 focus-visible:outline-ring',
        bg,
        rotation,
      )}
    >
      <p className="text-[16px] leading-snug font-bold text-foreground">
        {task.title}
      </p>

      <div className="mt-3 space-y-2.5">
        <p className={cn('text-[12px] font-semibold leading-snug', status.colorClass)}>
          {status.label}
          {task.dueAt ? ` · Due ${formatShortDueDate(task.dueAt)}` : ''}
        </p>

        {task.assigneeName && (
          <div className="flex items-center gap-2">
            <Avatar name={task.assigneeName} size={24} />
            <span className="truncate text-[13px] font-medium text-foreground">
              {task.assigneeName}
            </span>
          </div>
        )}
      </div>
    </button>
  )
}
