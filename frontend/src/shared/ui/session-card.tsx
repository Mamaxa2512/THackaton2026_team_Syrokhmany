import type { AgendaItem } from '@/entities/domain'
import { cn } from '@/shared/lib/cn'
import { getDurationMinutes } from '@/shared/lib/date'
import { Avatar } from '@/shared/ui/avatar'

export type SessionCardState = 'default' | 'selected' | 'dimmed'

export interface SessionCardProps {
  item: AgendaItem
  state: SessionCardState
  onClick: () => void
  compact?: boolean
}

export function SessionCard({
  item,
  state,
  onClick,
  compact = false,
}: SessionCardProps) {
  const duration = getDurationMinutes(item.timeSlot.startAt, item.timeSlot.endAt)
  const speaker = item.speakers?.[0]?.speaker
  const isBreak = item.type === 'BREAK' || item.type === 'LOGISTICS'
  const trackColor = item.track?.color ?? '#8E8E93'

  if (isBreak) {
    return (
      <button
        type="button"
        aria-pressed={state === 'selected'}
        onClick={onClick}
        className={cn(
          'w-full cursor-pointer rounded-[14px] px-4 py-3.5 text-left text-[14px] transition-all focus-visible:outline-2 focus-visible:outline-ring',
          state === 'selected'
            ? 'border-2 border-primary bg-background font-medium text-foreground'
            : 'bg-surface text-muted-foreground hover:bg-surface-strong/70',
        )}
      >
        {item.title}
        {item.room ? ` · ${item.room.name}` : ''}
      </button>
    )
  }

  return (
    <button
      type="button"
      aria-pressed={state === 'selected'}
      onClick={onClick}
      className={cn(
        'flex h-full w-full cursor-pointer flex-col justify-between rounded-[16px] p-3.5 text-left transition-all focus-visible:outline-2 focus-visible:outline-ring',
        state === 'selected' && 'border-2 border-primary bg-background',
        state === 'default' && 'bg-surface hover:bg-surface-strong/70',
        state === 'dimmed' && 'bg-surface opacity-60 hover:opacity-80',
      )}
    >
      <div>
        <div
          aria-hidden="true"
          className="mb-2.5 h-[4px] w-full rounded-full"
          style={{ backgroundColor: trackColor }}
        />
        <p
          className={cn(
            'font-bold leading-snug text-foreground',
            compact ? 'text-[15px]' : 'text-[16px]',
          )}
        >
          {item.title}
        </p>
        <p className="mt-1.5 text-[13px] text-muted-foreground">
          {item.room ? `${item.room.name} · ` : ''}
          {duration} min
        </p>
      </div>

      <div className="mt-3 space-y-2">
        {speaker && (
          <div className="flex items-center gap-2">
            <Avatar name={speaker.name} size={24} />
            <span className="truncate text-[13px] font-medium text-foreground">
              {speaker.name}
            </span>
          </div>
        )}
        {state === 'dimmed' && (
          <p className="text-[12px] font-medium leading-tight text-[#B45309]">
            Overlaps — tap to switch
          </p>
        )}
      </div>
    </button>
  )
}
