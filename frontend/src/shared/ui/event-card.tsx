import type { UserEventItem } from '@/entities/domain'
import { formatEventDateSpan, getEventPhase } from '@/shared/lib/date'
import { RoleBadge } from '@/shared/ui/role-badge'
import { StatusChip, type StatusChipVariant } from '@/shared/ui/status-chip'

export interface EventCardProps {
  event: UserEventItem
  onClick: () => void
}

export function EventCard({ event, onClick }: EventCardProps) {
  const phase = getEventPhase(event.startAt, event.endAt)
  const chipStatus: StatusChipVariant =
    event.status === 'CANCELLED'
      ? 'cancelled'
      : event.status === 'DRAFT'
        ? 'draft'
        : phase

  const dateText = formatEventDateSpan(
    event.startAt,
    event.endAt,
    event.timezone,
  )
  const place = event.venue?.city ?? event.venue?.name ?? 'Online'

  return (
    <button
      type="button"
      onClick={onClick}
      className="card-elevated w-full cursor-pointer rounded-[18px] border border-black/[0.045] bg-surface p-4 text-left transition-all duration-200 hover:-translate-y-0.5 hover:border-black/[0.09] hover:shadow-md active:scale-[0.985] focus-visible:outline-2 focus-visible:outline-ring"
    >
      <div className="mb-3 flex items-center justify-between gap-2">
        <StatusChip status={chipStatus} />
        <RoleBadge role={event.role} />
      </div>
      <h2 className="text-[19px] font-bold tracking-tight text-foreground">
        {event.title}
      </h2>
      <p className="mt-1.5 text-[14px] text-muted-foreground">
        {dateText} · {place}
      </p>
    </button>
  )
}
