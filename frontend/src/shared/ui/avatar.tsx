import { cn } from '@/shared/lib/cn'

export type AvatarSize = 22 | 24 | 32 | 40 | 56 | 80

const SIZE_CLASSES: Record<AvatarSize, string> = {
  22: 'h-[22px] w-[22px] text-[10px]',
  24: 'h-6 w-6 text-[10px]',
  32: 'h-8 w-8 text-[12px]',
  40: 'h-10 w-10 text-[13px]',
  56: 'h-14 w-14 text-[18px]',
  80: 'h-20 w-20 text-[24px]',
}

function getInitials(name: string | null | undefined): string {
  if (!name?.trim()) return 'ME'
  const parts = name.trim().split(/\s+/)
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase()
  return `${parts[0][0]}${parts[parts.length - 1][0]}`.toUpperCase()
}

export interface AvatarProps {
  name?: string | null
  initials?: string
  imageUrl?: string | null
  size?: AvatarSize
  className?: string
}

export function Avatar({
  name,
  initials,
  imageUrl,
  size = 32,
  className,
}: AvatarProps) {
  const display = initials ?? getInitials(name)

  if (imageUrl) {
    return (
      <img
        src={imageUrl}
        alt={name ?? 'Avatar'}
        className={cn(
          'shrink-0 rounded-full object-cover',
          SIZE_CLASSES[size],
          className,
        )}
      />
    )
  }

  return (
    <span
      aria-hidden="true"
      className={cn(
        'inline-flex shrink-0 items-center justify-center rounded-full bg-primary-soft font-bold text-primary',
        SIZE_CLASSES[size],
        className,
      )}
    >
      {display}
    </span>
  )
}
