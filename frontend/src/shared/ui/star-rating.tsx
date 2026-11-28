import { Star } from 'lucide-react'
import { cn } from '@/shared/lib/cn'

export interface StarRatingProps {
  value: number
  onChange: (value: number) => void
  size?: 'md' | 'lg'
  label?: string
  className?: string
}

export function StarRating({
  value,
  onChange,
  size = 'md',
  label = 'Rating',
  className,
}: StarRatingProps) {
  const iconClass = size === 'lg' ? 'h-8 w-8' : 'h-7 w-7'

  return (
    <div
      role="radiogroup"
      aria-label={label}
      className={cn('inline-flex items-center gap-1.5', className)}
    >
      {[1, 2, 3, 4, 5].map((star) => {
        const filled = star <= value
        return (
          <button
            key={star}
            type="button"
            role="radio"
            aria-checked={value === star}
            aria-label={`${star} of 5 stars`}
            onClick={() => onChange(star)}
            className="inline-flex h-10 w-10 cursor-pointer items-center justify-center rounded-full transition-transform active:scale-95 focus-visible:outline-2 focus-visible:outline-ring"
          >
            <Star
              className={cn(
                iconClass,
                filled
                  ? 'fill-primary text-primary'
                  : 'fill-transparent text-[#D4D4D8]',
              )}
              strokeWidth={1.8}
            />
          </button>
        )
      })}
    </div>
  )
}
