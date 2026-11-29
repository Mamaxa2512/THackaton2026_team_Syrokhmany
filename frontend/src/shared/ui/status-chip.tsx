import { cn } from '@/shared/lib/cn'

export type StatusChipVariant =
  | 'live'
  | 'upcoming'
  | 'ended'
  | 'registered'
  | 'draft'
  | 'cancelled'

const STYLES: Record<StatusChipVariant, string> = {
  live: 'bg-primary text-primary-foreground font-semibold tracking-wide',
  upcoming: 'bg-muted text-muted-foreground font-semibold',
  ended: 'bg-transparent px-0 text-muted-foreground font-medium',
  registered: 'bg-dark-card text-white font-semibold',
  draft: 'bg-warning-surface text-warning-foreground font-semibold',
  cancelled: 'bg-destructive/15 text-destructive font-semibold',
}

const LABELS: Record<StatusChipVariant, string> = {
  live: 'LIVE NOW',
  upcoming: 'Upcoming',
  ended: 'Ended',
  registered: 'Registered',
  draft: 'Draft',
  cancelled: 'Cancelled',
}

export interface StatusChipProps {
  status: StatusChipVariant
  label?: string
  className?: string
}

export function StatusChip({ status, label, className }: StatusChipProps) {
  return (
    <span
      className={cn(
        'inline-flex h-7 items-center rounded-full px-3 text-[12px] leading-none',
        STYLES[status],
        className,
      )}
    >
      {label ?? LABELS[status]}
    </span>
  )
}
