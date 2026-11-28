import { MapPin } from 'lucide-react'
import { cn } from '@/shared/lib/cn'

export interface PlaceCardProps {
  name: string
  address: string
  onClick?: () => void
  className?: string
}

export function PlaceCard({
  name,
  address,
  onClick,
  className,
}: PlaceCardProps) {
  const Container = onClick ? 'button' : 'div'

  return (
    <Container
      {...(onClick ? { type: 'button' as const, onClick } : {})}
      className={cn(
        'block w-full overflow-hidden rounded-[16px] border border-border bg-background text-left transition-colors',
        onClick && 'cursor-pointer hover:border-primary/60',
        className,
      )}
    >
      <div className="relative flex h-[120px] flex-col items-center justify-center gap-1.5 bg-[#E7ECEF]">
        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-0 opacity-35"
          style={{
            backgroundImage:
              'linear-gradient(to right, #cbd5e1 1px, transparent 1px), linear-gradient(to bottom, #cbd5e1 1px, transparent 1px)',
            backgroundSize: '28px 28px',
          }}
        />
        <MapPin
          className="relative h-8 w-8 text-primary"
          strokeWidth={2.2}
          aria-hidden="true"
        />
        <span className="relative text-[13px] font-medium text-muted-foreground">
          Map preview
        </span>
      </div>
      <div className="space-y-1 p-4">
        <p className="text-[17px] font-bold text-foreground">
          {name || 'Select venue'}
        </p>
        <p className="text-[13px] leading-snug text-muted-foreground">
          {address || 'Tap to set venue name and street address'}
        </p>
      </div>
    </Container>
  )
}
