import { MapPin } from 'lucide-react'
import { useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { useEventDetail } from '@/features/events/use-events'
import { doSessionsOverlap } from '@/shared/api/plan'
import {
  formatEventDateSpan,
  formatTimeInTimezone,
  getEventPhase,
} from '@/shared/lib/date'
import { BottomSheet } from '@/shared/ui/bottom-sheet'
import { Button } from '@/shared/ui/button'
import { NowCard } from '@/shared/ui/now-card'
import { ScreenLayout } from '@/shared/ui/screen-layout'
import { StatusChip } from '@/shared/ui/status-chip'

export function EventNowPage() {
  const { slug = '' } = useParams()
  const navigate = useNavigate()
  const { data: event, isPending } = useEventDetail(slug)
  const [directionsOpen, setDirectionsOpen] = useState(false)

  if (isPending || !event) {
    return (
      <ScreenLayout
        headerVariant="back"
        title="Now"
        tabRole="attendee"
        activeTab="now"
        eventSlug={slug}
      >
        <div className="space-y-4 pt-2">
          <div className="h-[156px] animate-pulse rounded-[18px] bg-surface" />
          <div className="h-[164px] animate-pulse rounded-[18px] bg-surface" />
        </div>
      </ScreenLayout>
    )
  }

  const phase = getEventPhase(event.startAt, event.endAt)
  const selectedIds = new Set(event.selectedAgendaItemIds)
  const sortedAgenda = [...event.agenda].sort((a, b) => a.order - b.order)

  const currentItem =
    sortedAgenda.find((item) => item.status === 'LIVE') ?? sortedAgenda[0]

  const plannedItems = sortedAgenda.filter((item) => selectedIds.has(item.id))
  const dayItems = (plannedItems.length > 0 ? plannedItems : sortedAgenda).slice(
    0,
    4,
  )

  const nextItem =
    dayItems.find((item) => item.id !== currentItem?.id) ?? sortedAgenda[1]

  const conflictingWithNext = nextItem
    ? sortedAgenda.find((item) => doSessionsOverlap(item, nextItem))
    : undefined

  const dateSpan = formatEventDateSpan(
    event.startAt,
    event.endAt,
    event.timezone,
  )

  return (
    <ScreenLayout
      headerVariant="back"
      title={event.title}
      tabRole="attendee"
      activeTab="now"
      eventSlug={event.slug}
    >
      <div className="space-y-4 pt-2">
        <section className="rounded-[18px] border border-border bg-background p-4">
          <div className="flex flex-wrap items-center gap-2.5">
            <StatusChip status={phase} />
            <span className="text-[14px] text-muted-foreground">
              Day 1 of 2 · {event.venue?.city ?? 'Online'}
            </span>
          </div>
          <h2 className="mt-3 text-[21px] font-bold tracking-tight text-foreground">
            {event.title}
          </h2>
          <p className="mt-1.5 line-clamp-3 text-[14px] leading-relaxed text-muted-foreground">
            {event.description}
          </p>
          <p className="mt-3 text-[13px] font-semibold text-foreground">
            {dateSpan}
            {event.venue ? ` · ${event.venue.name}` : ''}
          </p>
        </section>

        {currentItem && (
          <NowCard item={currentItem} timeZone={event.timezone} />
        )}

        {nextItem && (
          <section className="rounded-[18px] border border-border bg-background p-4">
            <p className="text-[12px] font-semibold tracking-wider text-muted-foreground uppercase">
              NEXT · {formatTimeInTimezone(nextItem.timeSlot.startAt, event.timezone)} · in 15 min
            </p>
            <h3 className="mt-2 text-[20px] font-bold tracking-tight text-foreground">
              {nextItem.title}
            </h3>
            <p className="mt-1 text-[14px] font-medium text-[#B45309]">
              {nextItem.room ? `${nextItem.room.name}` : 'Main Stage'}
              {conflictingWithNext
                ? ` · Overlaps with ${conflictingWithNext.title}`
                : ''}
            </p>
            {nextItem.room && (
              <div className="mt-3 flex justify-center">
                <Button
                  variant="ghost"
                  onClick={() => setDirectionsOpen(true)}
                >
                  Directions to {nextItem.room.name}
                </Button>
              </div>
            )}
          </section>
        )}

        <section className="space-y-2.5 pt-1" aria-labelledby="your-day-heading">
          <h3
            id="your-day-heading"
            className="text-[14px] font-medium text-muted-foreground"
          >
            Your day
          </h3>
          <div className="space-y-2">
            {dayItems.map((item) => {
              const dotColor = item.track?.color ?? '#8E8E93'
              const isCurrent = item.id === currentItem?.id
              const isNext = item.id === nextItem?.id
              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => navigate(`/events/${event.slug}/schedule`)}
                  className="flex w-full cursor-pointer items-center gap-3 rounded-[14px] bg-surface px-4 py-3.5 text-left transition-colors hover:bg-surface-strong/70"
                >
                  <span className="w-12 shrink-0 text-[14px] font-bold text-foreground">
                    {formatTimeInTimezone(item.timeSlot.startAt, event.timezone)}
                  </span>
                  <span
                    aria-hidden="true"
                    className="h-2.5 w-2.5 shrink-0 rounded-full"
                    style={{ backgroundColor: dotColor }}
                  />
                  <span className="min-w-0 flex-1 truncate text-[15px] font-medium text-foreground">
                    {item.title}
                  </span>
                  {isCurrent && (
                    <span className="shrink-0 rounded-full bg-primary-soft px-2 py-0.5 text-[11px] font-semibold text-primary">
                      Now
                    </span>
                  )}
                  {!isCurrent && isNext && (
                    <span className="shrink-0 rounded-full bg-background px-2 py-0.5 text-[11px] font-semibold text-muted-foreground">
                      Next
                    </span>
                  )}
                </button>
              )
            })}
          </div>
        </section>
      </div>

      <BottomSheet
        open={directionsOpen}
        title={nextItem?.room ? `Directions to ${nextItem.room.name}` : 'Venue map'}
        onClose={() => setDirectionsOpen(false)}
      >
        <div className="space-y-4">
          <div className="relative h-[180px] w-full overflow-hidden rounded-[16px] bg-[#E7ECEF]">
            <div
              aria-hidden="true"
              className="absolute inset-0 opacity-40"
              style={{
                backgroundImage:
                  'linear-gradient(to right, #cbd5e1 1px, transparent 1px), linear-gradient(to bottom, #cbd5e1 1px, transparent 1px)',
                backgroundSize: '24px 24px',
              }}
            />
            <div
              className="absolute flex -translate-x-1/2 -translate-y-1/2 flex-col items-center"
              style={{
                left: `${Math.round((nextItem?.room?.mapX ?? 0.5) * 100)}%`,
                top: `${Math.round((nextItem?.room?.mapY ?? 0.5) * 100)}%`,
              }}
            >
              <span className="rounded-full bg-dark-card px-2.5 py-0.5 text-[11px] font-semibold text-white shadow">
                {nextItem?.room?.name ?? 'Hall'}
              </span>
              <MapPin className="mt-1 h-7 w-7 text-primary" />
            </div>
          </div>
          <div className="space-y-1 text-[14px]">
            <p className="font-semibold text-foreground">
              {event.venue?.name}
            </p>
            <p className="text-muted-foreground">
              {nextItem?.room?.floor
                ? `Floor: ${nextItem.room.floor}`
                : event.venue?.address}
            </p>
            <p className="pt-1 text-muted-foreground">
              Follow the Magenta signage from Main Hall toward the elevators.
              Approx. 3 min walk.
            </p>
          </div>
          <Button
            variant="primary"
            fullWidth
            onClick={() => setDirectionsOpen(false)}
          >
            Got it
          </Button>
        </div>
      </BottomSheet>
    </ScreenLayout>
  )
}
