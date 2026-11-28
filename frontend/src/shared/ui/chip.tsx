import type { ButtonHTMLAttributes } from 'react'
import { cn } from '@/shared/lib/cn'

export interface ChipProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  active?: boolean
}

export function Chip({
  active = false,
  className,
  type = 'button',
  ...props
}: ChipProps) {
  return (
    <button
      type={type}
      aria-pressed={active}
      className={cn(
        'inline-flex min-h-10 cursor-pointer items-center justify-center rounded-full px-4 text-[14px] font-medium transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring',
        active
          ? 'bg-dark-card text-white'
          : 'bg-surface text-foreground hover:bg-surface-strong',
        className,
      )}
      {...props}
    />
  )
}
