import type { AgendaItem } from '@/entities/domain'
import { cn } from '@/shared/lib/cn'
import { formatDurationMinutes, getDurationMinutes } from '@/shared/lib/date'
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
  const duration = formatDurationMinutes(
    getDurationMinutes(item.timeSlot.startAt, item.timeSlot.endAt),
  )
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
          'w-full cursor-pointer rounded-[14px] px-4 py-3.5 text-left text-[14px] transition-all duration-150 active:scale-[0.99] focus-visible:outline-2 focus-visible:outline-ring',
          state === 'selected'
            ? 'border-2 border-primary bg-white font-medium text-foreground shadow-xs'
            : 'border border-black/[0.04] bg-white/75 text-muted-foreground backdrop-blur-sm hover:bg-white',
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
        'card-elevated flex h-full w-full cursor-pointer flex-col justify-between rounded-[16px] p-3.5 text-left transition-all duration-200 hover:-translate-y-0.5 active:scale-[0.985] focus-visible:outline-2 focus-visible:outline-ring',
        state === 'selected' && 'border-2 border-primary bg-white shadow-md',
        state === 'default' &&
          'border border-black/[0.045] bg-surface hover:border-black/[0.09]',
        state === 'dimmed' &&
          'border border-black/[0.04] bg-white/70 opacity-65 hover:opacity-85',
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
          {duration}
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
