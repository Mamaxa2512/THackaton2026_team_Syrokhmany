import type { EventUiRole } from '@/entities/domain'
import { cn } from '@/shared/lib/cn'

export interface RoleBadgeProps {
  role: EventUiRole
  className?: string
}

export function RoleBadge({ role, className }: RoleBadgeProps) {
  const isOrganizer = role === 'ORGANIZER'
  return (
    <span
      className={cn(
        'inline-flex h-7 items-center rounded-full px-3 text-[12px] font-semibold leading-none',
        isOrganizer
          ? 'bg-primary-soft text-primary'
          : 'bg-surface text-muted-foreground font-medium',
        className,
      )}
    >
      {isOrganizer ? 'Organizer' : 'Participant'}
    </span>
  )
}
